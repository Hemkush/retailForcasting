"""TrainingNode — retrain LightGBM in shadow mode (Staging, not Production).

Shadow mode means the new model is registered in MLflow as a Staging version
and is never used for live forecasts until EvaluationNode explicitly promotes
it.  The training run_id is stored in state for EvaluationNode to pick up.

Supported actions:
  RETRAIN_FULL        — train on full feature Parquet minus the 28-day holdout
  RETRAIN_INCREMENTAL — train only on the most recent INCREMENTAL_DAYS rows
                        (fast rolling-window retrain, less compute)

Both modes:
  - Skip Optuna HPO (uses model defaults) to keep the shadow run fast.
  - Register the new model version as Staging in MLflow Model Registry.
  - Evaluate on the 28-day holdout and store metrics in state for EvaluationNode.
"""

import os
import tempfile
from pathlib import Path

import mlflow

from agents.db import save_decision
from agents.state import AgentState
from core.config import settings
from core.database import AsyncSessionLocal
from core.logging import get_logger
from models.mlflow_utils import REQUIRED_TAGS, disable_lgb_autolog, enable_lgb_autolog

logger = get_logger(__name__)

FEATURES_PATH = Path("data/features/m5_features.parquet")
HOLDOUT_DAYS = 28
INCREMENTAL_DAYS = 90  # rolling window for RETRAIN_INCREMENTAL


async def training_node(state: AgentState) -> AgentState:
    """Retrain LightGBM in shadow mode; evaluate on holdout."""
    action = state.get("recommended_action") or "RETRAIN_FULL"
    logger.info({
        "node": "TrainingNode",
        "action": action,
        "store_id": state["store_id"],
        "item_id": state["item_id"],
    })

    if not FEATURES_PATH.exists():
        msg = f"Feature Parquet not found at {FEATURES_PATH} — skipping shadow training"
        logger.error(msg)
        return {**state, "error": msg, "new_model_run_id": None}

    mlflow.set_tracking_uri(settings.mlflow_tracking_uri)
    mlflow.set_experiment(settings.mlflow_experiment_name)

    run_id = ""
    challenger_mape: float = 0.0
    challenger_coverage: float = 0.0

    try:
        from models.lightgbm_global import LightGBMGlobal

        # Load features
        df = LightGBMGlobal.load_features(FEATURES_PATH)
        logger.info("Features loaded: %d rows, %s to %s",
                    len(df), df["date"].min().date(), df["date"].max().date())

        # Split holdout
        max_date = df["date"].max()
        holdout_cutoff = max_date - __import__("pandas").Timedelta(days=HOLDOUT_DAYS)
        holdout_df = df[df["date"] > holdout_cutoff].copy()
        train_base = df[df["date"] <= holdout_cutoff].copy()

        if action == "RETRAIN_INCREMENTAL":
            incr_cutoff = holdout_cutoff - __import__("pandas").Timedelta(days=INCREMENTAL_DAYS)
            train_df = train_base[train_base["date"] > incr_cutoff].copy()
            training_mode = "incremental"
        else:
            train_df = train_base
            training_mode = "shadow"

        logger.info(
            "Training window: %d rows (%s to %s), mode=%s",
            len(train_df), train_df["date"].min().date(),
            train_df["date"].max().date(), training_mode,
        )

        # Train (HPO disabled for shadow runs — speed over perfect params)
        disable_lgb_autolog()
        model = LightGBMGlobal()

        enable_lgb_autolog()
        with mlflow.start_run(run_name=f"shadow_{training_mode}") as run:
            run_id = run.info.run_id
            mlflow.set_tags({
                **REQUIRED_TAGS,
                "model_type": "lightgbm_global",
                "training_mode": training_mode,
                "triggered_by": state.get("trigger", "scheduled"),
                "store_id": state["store_id"],
                "item_id": state["item_id"],
                "root_cause": state.get("root_cause") or "",
            })

            model.fit(train_df)

            # Evaluate on holdout
            if not holdout_df.empty:
                preds = model.predict(holdout_df)
                metrics = model.evaluate(preds, holdout_df)
                challenger_mape = metrics.get("mape", 0.0)
                challenger_coverage = metrics.get("coverage", 0.0)
                mlflow.log_metrics({
                    "mape":          challenger_mape,
                    "rmse":          metrics.get("rmse", 0.0),
                    "coverage":      challenger_coverage,
                    "business_cost": metrics.get("business_cost", 0.0),
                })
                logger.info(
                    "Shadow evaluation: mape=%.4f coverage=%.3f",
                    challenger_mape, challenger_coverage,
                )

            # Save model artifact
            with tempfile.TemporaryDirectory() as tmpdir:
                save_path = os.path.join(tmpdir, "lightgbm_global.joblib")
                model.save(save_path)
                mlflow.log_artifact(save_path, artifact_path="model")

        # Register as Staging (shadow mode — not yet Production)
        from models.registry import ModelRegistry
        registry = ModelRegistry()
        registry.register_challenger(run_id, "lightgbm_global")
        logger.info("Challenger registered in Staging: run_id=%s", run_id)

    except Exception as exc:
        logger.error("TrainingNode failed: %s", exc)
        disable_lgb_autolog()
        return {
            **state,
            "error": str(exc),
            "new_model_run_id": None,
            "new_model_mape": None,
            "new_model_coverage": None,
            "training_mode": action,
        }

    # ── Audit log ──────────────────────────────────────────────────────────
    async with AsyncSessionLocal() as db:
        try:
            await save_decision(
                db=db,
                node="TrainingNode",
                input_context={
                    "store_id": state["store_id"],
                    "item_id": state["item_id"],
                    "action": action,
                    "root_cause": state.get("root_cause"),
                },
                decision=f"SHADOW_MODEL_TRAINED run_id={run_id}",
                rationale=(
                    f"Shadow {training_mode} retrain completed. "
                    f"Challenger MAPE={challenger_mape:.4f} "
                    f"coverage={challenger_coverage:.3f}"
                ),
                root_cause=state.get("root_cause"),
                outcome="COMPLETED",
                mape_before=state.get("mape_current"),
                mape_after=challenger_mape or None,
                run_id=run_id,
            )
            await db.commit()
        except Exception as exc:
            logger.warning("Audit log write failed: %s", exc)

    return {
        **state,
        "new_model_run_id": run_id,
        "new_model_mape": challenger_mape,
        "new_model_coverage": challenger_coverage,
        "training_mode": training_mode,
    }
