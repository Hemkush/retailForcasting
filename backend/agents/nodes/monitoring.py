"""MonitoringNode — entry point for every agent run.

Responsibilities:
  1. Check circuit breaker state (open = no autonomous action possible).
  2. Load the last 7 days of actuals for the given store/item from the
     feature Parquet via DuckDB.
  3. Score the production (champion) LightGBM model on those 7 days and
     compute the current rolling MAPE.
  4. Load the prior 28-day reference window and run a PSI drift check.
  5. Emit drift_detected=True if PSI > 0.2 OR if MAPE has degraded more
     than MAPE_ALERT_THRESHOLD vs the last known baseline.
  6. Write an audit row to agent_decisions.

Runs every hour via the Prefect scheduled flow (see pipelines/prefect_flows.py).
"""

import json
import tempfile
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Optional

import duckdb
import numpy as np
import pandas as pd
from sqlalchemy import text

from agents.db import save_decision, save_drift_alert
from core.websocket import publish_agent_event
from agents.safety import circuit_breaker
from agents.state import AgentState
from core.database import AsyncSessionLocal
from core.logging import get_logger
from monitoring.drift import run_drift_check
from monitoring.metrics import compute_mape

logger = get_logger(__name__)

FEATURES_PATH = Path("data/features/m5_features.parquet")
# Trigger diagnosis if rolling MAPE exceeds baseline by more than this
MAPE_ALERT_THRESHOLD = 0.05


async def monitoring_node(state: AgentState) -> AgentState:
    """Entry node — check breaker, compute MAPE, run drift detection."""
    logger.info({
        "node": "MonitoringNode",
        "store_id": state["store_id"],
        "item_id": state["item_id"],
        "trigger": state.get("trigger", "scheduled"),
    })

    updates: dict = {
        "mape_current": None,
        "mape_baseline": None,
        "drift_detected": False,
        "drift_type": None,
        "psi_score": 0.0,
        "circuit_breaker_open": False,
        "error": None,
    }

    async with AsyncSessionLocal() as db:

        # ── 1. Circuit breaker ────────────────────────────────────────────────
        try:
            cb_open = await circuit_breaker.is_open(db)
            updates["circuit_breaker_open"] = cb_open
            if cb_open:
                logger.warning(
                    "Circuit breaker is open — monitoring proceeds but "
                    "autonomous retraining is blocked"
                )
        except Exception as exc:
            logger.warning("Circuit breaker check failed: %s", exc)

        # ── 2 & 3. Load data, score champion, compute MAPE ───────────────────
        try:
            mape_current, current_df, reference_df = _load_and_score(state)
            if mape_current is not None:
                updates["mape_current"] = mape_current

            # Fetch last known baseline MAPE from audit log
            baseline = await _get_baseline_mape(db, state["store_id"], state["item_id"])
            updates["mape_baseline"] = baseline

            # MAPE degradation check
            if (
                mape_current is not None
                and baseline is not None
                and mape_current - baseline > MAPE_ALERT_THRESHOLD
            ):
                updates["drift_detected"] = True
                updates["drift_type"] = "CONCEPT_DRIFT"
                logger.info(
                    "MAPE degradation: current=%.4f baseline=%.4f delta=%.4f",
                    mape_current, baseline, mape_current - baseline,
                )

            # ── 4. PSI drift check ────────────────────────────────────────────
            if current_df is not None and reference_df is not None:
                drift = run_drift_check(
                    reference_df, current_df,
                    state["store_id"], state["item_id"],
                )
                updates["psi_score"] = drift["psi_score"]
                if drift["drift_detected"]:
                    updates["drift_detected"] = True
                    # DATA_DRIFT takes priority over CONCEPT_DRIFT label
                    updates["drift_type"] = drift["drift_type"]

        except Exception as exc:
            logger.error("Monitoring data pipeline failed: %s", exc)
            updates["error"] = str(exc)

        # ── 5. Audit log ──────────────────────────────────────────────────────
        try:
            decision = "DRIFT_DETECTED" if updates["drift_detected"] else "NO_DRIFT"
            rationale = (
                f"MAPE={updates.get('mape_current') or 0.0:.4f} "
                f"PSI={updates.get('psi_score') or 0.0:.4f} "
                f"drift_type={updates.get('drift_type') or 'none'}"
            )
            await save_decision(
                db=db,
                node="MonitoringNode",
                input_context={
                    "store_id": state["store_id"],
                    "item_id": state["item_id"],
                    "trigger": state.get("trigger", "scheduled"),
                },
                decision=decision,
                rationale=rationale,
                outcome="COMPLETED",
                mape_before=updates.get("mape_current"),
            )
            await db.commit()
        except Exception as exc:
            logger.warning("Audit log write failed: %s", exc)

        # ── 6. Publish WebSocket event ────────────────────────────────────────
        await publish_agent_event({
            "event_type": "DRIFT_DETECTED" if updates.get("drift_detected") else "NO_DRIFT",
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "severity": "WARNING" if updates.get("drift_detected") else "INFO",
            "message": (
                f"Drift detected for {state['store_id']}/{state['item_id']}: "
                f"{updates.get('drift_type')} (PSI={updates.get('psi_score', 0):.3f})"
                if updates.get("drift_detected")
                else f"No drift for {state['store_id']}/{state['item_id']} "
                     f"(MAPE={updates.get('mape_current', 0):.4f})"
            ),
            "payload": {
                "store_id": state["store_id"],
                "item_id": state["item_id"],
                "drift_type": updates.get("drift_type"),
                "psi_score": updates.get("psi_score"),
                "mape_current": updates.get("mape_current"),
            },
        })

        # ── 7. Write drift_alert row when drift is detected ───────────────────
        if updates.get("drift_detected") and updates.get("drift_type"):
            try:
                async with AsyncSessionLocal() as drift_db:
                    await save_drift_alert(
                        db=drift_db,
                        store_id=state["store_id"],
                        item_id=state["item_id"],
                        drift_type=updates["drift_type"],
                        psi_score=updates.get("psi_score") or 0.0,
                        decision_id=None,
                    )
                    await drift_db.commit()
            except Exception as exc:
                logger.warning("Drift alert write failed: %s", exc)

    return {**state, **updates}


# ── Helpers ───────────────────────────────────────────────────────────────────

def _load_and_score(
    state: AgentState,
) -> tuple[Optional[float], Optional[pd.DataFrame], Optional[pd.DataFrame]]:
    """Load feature windows and score champion model.

    Returns (mape_current, current_7d_df, reference_28d_df).
    Returns (None, None, None) if the feature Parquet is unavailable.
    """
    if not FEATURES_PATH.exists():
        logger.warning("Feature Parquet not found at %s — skipping MAPE computation", FEATURES_PATH)
        return None, None, None

    path_s = str(FEATURES_PATH).replace("\\", "/")
    store = state["store_id"]
    item = state["item_id"]

    try:
        con = duckdb.connect()

        max_date_row = con.execute(
            f"SELECT MAX(date) FROM read_parquet('{path_s}') "
            f"WHERE store_id = '{store}' AND item_id = '{item}'"
        ).fetchone()

        if not max_date_row or max_date_row[0] is None:
            con.close()
            return None, None, None

        max_date = pd.to_datetime(max_date_row[0])
        cutoff_7 = (max_date - timedelta(days=7)).strftime("%Y-%m-%d")
        cutoff_35 = (max_date - timedelta(days=35)).strftime("%Y-%m-%d")

        # Current 7-day window
        current_df: pd.DataFrame = con.execute(f"""
            SELECT *
            FROM read_parquet('{path_s}')
            WHERE store_id = '{store}'
              AND item_id  = '{item}'
              AND date     > '{cutoff_7}'
            ORDER BY date
        """).fetchdf()

        # Reference 28-day window (prior month)
        reference_df: pd.DataFrame = con.execute(f"""
            SELECT *
            FROM read_parquet('{path_s}')
            WHERE store_id = '{store}'
              AND item_id  = '{item}'
              AND date     > '{cutoff_35}'
              AND date    <= '{cutoff_7}'
            ORDER BY date
        """).fetchdf()

        con.close()

        if current_df.empty or "sales" not in current_df.columns:
            return None, None, None

        # Score champion model (best-effort)
        mape_current = _score_champion(current_df)

        return mape_current, current_df, reference_df

    except Exception as exc:
        logger.error("DuckDB feature load failed: %s", exc)
        return None, None, None


def _score_champion(current_df: pd.DataFrame) -> Optional[float]:
    """Load champion LightGBM from MLflow registry and score on current_df.

    Falls back to a naive rolling-mean forecast if the registry is unavailable
    so monitoring can still report an approximate MAPE.
    """
    try:
        import mlflow
        from models.lightgbm_global import LightGBMGlobal
        from models.registry import ModelRegistry

        registry = ModelRegistry()
        champion = registry.get_champion("lightgbm_global")
        if champion is None:
            raise RuntimeError("No champion registered")

        client = mlflow.tracking.MlflowClient()
        with tempfile.TemporaryDirectory() as tmpdir:
            local_path = client.download_artifacts(
                champion["run_id"], "model/lightgbm_global.joblib", tmpdir
            )
            model = LightGBMGlobal()
            model.load(local_path)

        preds = model.predict(current_df)
        actuals = current_df["sales"].values.astype(float)
        forecasts = np.array([p["forecast"] for p in preds], dtype=float)
        return compute_mape(actuals, forecasts)

    except Exception as exc:
        logger.debug("Champion model scoring failed (%s); using rolling-mean proxy", exc)

    # Naive proxy: rolling_7d_mean vs sales
    try:
        if "rolling_7d_mean" in current_df.columns:
            actuals = current_df["sales"].values.astype(float)
            forecasts = current_df["rolling_7d_mean"].fillna(0).values.astype(float)
            return compute_mape(actuals, forecasts)
    except Exception:
        pass

    return None


async def _get_baseline_mape(db, store_id: str, item_id: str) -> Optional[float]:
    """Return the most recent non-null mape_before from agent_decisions."""
    try:
        result = await db.execute(
            text("""
                SELECT mape_before
                FROM agent_decisions
                WHERE input_context->>'store_id' = :store
                  AND input_context->>'item_id'  = :item
                  AND mape_before IS NOT NULL
                ORDER BY timestamp DESC
                LIMIT 1
            """),
            {"store": store_id, "item": item_id},
        )
        row = result.fetchone()
        return float(row[0]) if row else None
    except Exception:
        return None
