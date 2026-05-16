#!/usr/bin/env python3
"""simulate_drift.py — inject synthetic drift and run the Demand-IQ agent loop.

Three scenarios exercise different detection and routing paths:

  psi_drift         Sales jump 4× in the last 7 days.
                    PSI > 0.20 → DATA_DRIFT detected.
                    → monitoring → diagnosis → decision → (retrain or human review)

  mape_degradation  rolling_7d_mean is deliberately stale (~10) while actual sales
                    stay at ~50.  MAPE delta > 0.05 → CONCEPT_DRIFT detected.
                    → same full-loop path, different root cause diagnosis.

  clean             Stable sales, accurate rolling mean.
                    No drift → graph exits after MonitoringNode (no DB writes
                    from downstream nodes).

Usage (always run from the backend/ directory):

    cd backend
    python ../experiments/simulate_drift.py                          # psi_drift
    python ../experiments/simulate_drift.py --scenario mape_degradation
    python ../experiments/simulate_drift.py --scenario clean
    python ../experiments/simulate_drift.py --scenario psi_drift --keep-parquet

Prerequisites:
    docker-compose up -d    # PostgreSQL + Redis + MLflow
    ollama serve            # llama3 for DiagnosisNode / DecisionNode
                            # (not required — nodes fall back to heuristics)
"""

import argparse
import asyncio
import json
import os
import sys
from datetime import date, timedelta
from pathlib import Path
from typing import Optional

import numpy as np
import pandas as pd

# ── Path bootstrap ─────────────────────────────────────────────────────────────
# Supports running from:  repo-root/, experiments/, or backend/
_HERE = Path(__file__).resolve().parent        # .../experiments/
_BACKEND = _HERE.parent / "backend"

if _BACKEND.exists():
    os.chdir(_BACKEND)
    if str(_BACKEND) not in sys.path:
        sys.path.insert(0, str(_BACKEND))
elif (Path.cwd() / "agents").exists():
    # Already inside backend/
    sys.path.insert(0, str(Path.cwd()))
else:
    print("ERROR: cannot locate backend/ directory. Run from repo root or backend/.")
    sys.exit(1)

# ── Simulation constants ───────────────────────────────────────────────────────
FEATURES_PATH   = Path("data/features/m5_features.parquet")
STORE_ID        = "CA_1"
ITEM_ID         = "FOODS_1_001_CA_1_SIMULATE"   # isolated from real M5 rows
BASELINE_MAPE   = 0.08    # seeded so MAPE-delta drift check has a reference
REF_DAYS        = 35      # days before the current window (monitoring reads last 28 of these)
CURRENT_DAYS    = 7       # current window the monitoring node scores


# ── Synthetic data generation ──────────────────────────────────────────────────

def _build_df(store_id: str, item_id: str, scenario: str) -> pd.DataFrame:
    """Return a DataFrame covering the reference + current windows.

    Monitoring reads:
      current_df   = rows where date > max_date - 7 days   (7 rows)
      reference_df = rows where date > max_date - 35 days AND <= max_date - 7 days
                     (28 rows for PSI)

    PSI with only 7 current samples is extremely noisy — even stable
    Poisson(50) data gives PSI ≈ 10 against a 28-sample reference because
    the percentile bins are almost never identically populated.  To make
    thresholds fire reliably and deterministically:

    psi_drift:        Poisson(50) reference, Poisson(200) current — non-overlapping
                      distributions guarantee PSI >> 0.20.

    mape_degradation: All sales = 50.0 (constant) so PSI == 0.0 exactly (all
                      samples fall in one bin → _compute_psi returns 0).
                      rolling_7d_mean stuck at 10 → MAPE = 0.80, delta 0.72 >> 0.05.

    clean:            All sales = 50.0, rolling_7d_mean = 49.0.
                      PSI = 0.0, MAPE delta = 0.02 - 0.08 = -0.06 < 0.05 → no drift.
    """
    rng    = np.random.default_rng(42)
    n      = REF_DAYS + CURRENT_DAYS    # 42 rows total
    today  = date.today()

    # Oldest first: today-42, today-41, ... today-1
    dates = [today - timedelta(days=(n - i)) for i in range(n)]

    if scenario == "psi_drift":
        # Non-overlapping distributions: reference ~[30-70], current ~[155-245]
        ref_sales = rng.poisson(lam=50,  size=REF_DAYS).astype(float)
        cur_sales = rng.poisson(lam=200, size=CURRENT_DAYS).astype(float)
        sales = np.concatenate([ref_sales, cur_sales])
        # rolling_7d_mean stays ~50 (computed before the spike shows in window)
        rolling_7d_mean = pd.Series(sales).rolling(7, min_periods=1).mean().values

    elif scenario == "mape_degradation":
        # Constant sales → all points identical → np.unique(edges) has 1 element
        # → _compute_psi returns 0.0 (PSI gate never fires)
        # Stale forecast → MAPE = 0.80 >> baseline 0.08 (MAPE gate fires)
        sales = np.full(n, 50.0)
        rolling_7d_mean = np.full(n, 10.0)

    else:  # clean
        # Constant sales, near-perfect forecast → PSI = 0, MAPE delta = -0.06 < 0.05
        sales = np.full(n, 50.0)
        rolling_7d_mean = np.full(n, 49.0)

    return pd.DataFrame({
        "date":             pd.to_datetime(dates),
        "store_id":         store_id,
        "item_id":          item_id,
        "sales":            sales,
        "rolling_7d_mean":  rolling_7d_mean,
        "rolling_28d_mean": pd.Series(sales).rolling(28, min_periods=1).mean().values,
        "rolling_7d_std":   pd.Series(sales).rolling(7, min_periods=1).std().fillna(0).values,
        # Lag features
        "lag_1":  np.roll(sales, 1),
        "lag_7":  np.roll(sales, 7),
        "lag_14": np.roll(sales, 14),
        "lag_28": np.roll(sales, 28),
        # Calendar
        "day_of_week":  pd.to_datetime(dates).dayofweek,
        "month":        pd.to_datetime(dates).month,
        "day_of_month": pd.to_datetime(dates).day,
    })


def _write_parquet(df: pd.DataFrame) -> None:
    """Merge synthetic rows into the features Parquet (non-destructive)."""
    FEATURES_PATH.parent.mkdir(parents=True, exist_ok=True)

    if FEATURES_PATH.exists():
        existing = pd.read_parquet(FEATURES_PATH)
        mask = (
            (existing["store_id"] == df["store_id"].iloc[0])
            & (existing["item_id"] == df["item_id"].iloc[0])
        )
        merged = pd.concat([existing[~mask], df], ignore_index=True)
        merged.to_parquet(FEATURES_PATH, index=False)
        print(f"  wrote {len(df)} synthetic rows → {FEATURES_PATH}  "
              f"(total rows now: {len(merged)})")
    else:
        df.to_parquet(FEATURES_PATH, index=False)
        print(f"  created {FEATURES_PATH} with {len(df)} rows")


def _remove_synthetic_rows(store_id: str, item_id: str) -> None:
    """Remove the simulation rows without touching real M5 data."""
    if not FEATURES_PATH.exists():
        return
    try:
        df = pd.read_parquet(FEATURES_PATH)
        mask = (df["store_id"] == store_id) & (df["item_id"] == item_id)
        cleaned = df[~mask]
        if cleaned.empty:
            FEATURES_PATH.unlink()
            print(f"[cleanup] deleted {FEATURES_PATH} (contained only synthetic rows)")
        else:
            cleaned.to_parquet(FEATURES_PATH, index=False)
            print(f"[cleanup] removed synthetic rows; {len(cleaned)} real rows remain")
    except Exception as exc:
        print(f"[cleanup] WARNING — could not clean up parquet: {exc}")


# ── Database helpers ───────────────────────────────────────────────────────────

async def _seed_baseline(store_id: str, item_id: str) -> Optional[str]:
    """Insert a historical MonitoringNode row so _get_baseline_mape() returns 0.08.

    Without this the MAPE-delta check in MonitoringNode is skipped (baseline=None),
    though PSI-based drift still works.
    """
    from sqlalchemy import text
    from core.database import AsyncSessionLocal

    async with AsyncSessionLocal() as db:
        try:
            result = await db.execute(
                text("""
                    INSERT INTO agent_decisions
                        (id, timestamp, node, input_context, decision,
                         rationale, root_cause, outcome, mape_before,
                         mape_after, openai_tokens_used)
                    VALUES
                        (gen_random_uuid(),
                         NOW() - INTERVAL '2 hours',
                         'MonitoringNode',
                         CAST(:ctx AS jsonb),
                         'NO_DRIFT',
                         'Seeded baseline MAPE for drift simulation',
                         NULL, 'COMPLETED', :mape, NULL, 0)
                    RETURNING id
                """),
                {
                    "ctx": json.dumps({
                        "store_id": store_id,
                        "item_id": item_id,
                        "trigger": "seed",
                    }),
                    "mape": BASELINE_MAPE,
                },
            )
            row = result.fetchone()
            await db.commit()
            seed_id = str(row[0]) if row else None
            print(f"  seeded baseline MAPE={BASELINE_MAPE} → decision id={seed_id}")
            return seed_id
        except Exception as exc:
            print(f"  WARNING: DB unavailable — baseline not seeded ({exc})")
            print("           MAPE-delta check disabled; PSI check still active.")
            return None


async def _print_audit_log(store_id: str, item_id: str) -> None:
    """Query agent_decisions and pretty-print all rows for this store/item."""
    from sqlalchemy import text
    from core.database import AsyncSessionLocal

    async with AsyncSessionLocal() as db:
        try:
            result = await db.execute(
                text("""
                    SELECT id, timestamp, node, decision, rationale,
                           root_cause, outcome, mape_before, mape_after, run_id
                    FROM agent_decisions
                    WHERE input_context->>'store_id' = :store
                      AND input_context->>'item_id'  = :item
                    ORDER BY timestamp ASC
                """),
                {"store": store_id, "item": item_id},
            )
            rows = result.fetchall()
        except Exception as exc:
            print(f"  WARNING: could not read audit log ({exc})")
            print("  Is PostgreSQL running? Try: docker-compose up -d")
            return

    LINE = "─" * 72
    print(f"\n{LINE}")
    print(f"  AUDIT LOG — agent_decisions")
    print(f"  Store: {store_id}   Item: {item_id}")
    print(LINE)

    if not rows:
        print("  (no rows found)")
        return

    for r in rows:
        id_, ts, node, decision, rationale, root_cause, outcome, mape_b, mape_a, run_id = r
        print()
        print(f"  [{ts}]")
        print(f"  Node     : {node}")
        print(f"  Decision : {decision}")
        print(f"  Outcome  : {outcome}   RootCause: {root_cause or '—'}")
        if mape_b is not None:
            print(f"  MAPE     : before={mape_b:.4f}  after={mape_a if mape_a is not None else '—'}")
        if run_id:
            print(f"  MLflow   : run_id={run_id}")
        if rationale:
            print(f"  Rationale: {rationale[:120]}{'…' if len(rationale) > 120 else ''}")

    print(f"\n  Total rows: {len(rows)}")
    print(LINE)


async def _print_human_review_queue(store_id: str, item_id: str) -> None:
    """Print any human_review_queue rows created during this run."""
    from sqlalchemy import text
    from core.database import AsyncSessionLocal

    async with AsyncSessionLocal() as db:
        try:
            result = await db.execute(
                text("""
                    SELECT id, created_at, alert_type, agent_recommendation, status
                    FROM human_review_queue
                    WHERE context->>'store_id' = :store
                      AND context->>'item_id'  = :item
                    ORDER BY created_at DESC
                    LIMIT 5
                """),
                {"store": store_id, "item": item_id},
            )
            rows = result.fetchall()
        except Exception:
            return

    if not rows:
        return

    print("\n  HUMAN REVIEW QUEUE (items pending PLANNER approval):")
    for r in rows:
        print(f"    id={r[0]}  alert={r[2]}  status={r[4]}")
        print(f"    {r[3][:100]}")


# ── Main ───────────────────────────────────────────────────────────────────────

async def main(
    scenario: str,
    store_id: str,
    item_id: str,
    no_seed: bool,
    keep_parquet: bool,
) -> None:
    SEP = "=" * 72
    print(f"\n{SEP}")
    print(f"  Demand-IQ Drift Simulation")
    print(f"  Scenario : {scenario}")
    print(f"  Store    : {store_id}")
    print(f"  Item     : {item_id}")
    print(SEP)

    # ── Step 1: write synthetic feature Parquet ────────────────────────────────
    print("\n[1/4] Writing synthetic feature data...")
    df = _build_df(store_id, item_id, scenario)
    _write_parquet(df)

    # Preview what the monitoring node will see
    cur_window = df.tail(CURRENT_DAYS)
    ref_window = df.iloc[-(CURRENT_DAYS + 28):-CURRENT_DAYS]
    print(f"\n  Reference window ({len(ref_window)} days):")
    print(f"    sales   mean={ref_window['sales'].mean():.1f}   std={ref_window['sales'].std():.1f}")
    print(f"  Current window ({len(cur_window)} days):")
    print(f"    sales   mean={cur_window['sales'].mean():.1f}   std={cur_window['sales'].std():.1f}")
    print(f"    rolling_7d_mean  mean={cur_window['rolling_7d_mean'].mean():.1f}")

    # Rough preview of what PSI and MAPE we expect
    from monitoring.drift import _compute_psi
    preview_psi = _compute_psi(
        ref_window["sales"].values.astype(float),
        cur_window["sales"].values.astype(float),
    )
    if cur_window["sales"].values.mean() != 0:
        preview_mape = float(
            np.mean(
                np.abs(
                    (cur_window["sales"].values - cur_window["rolling_7d_mean"].values)
                    / np.where(cur_window["sales"].values == 0, 1, cur_window["sales"].values)
                )
            )
        )
    else:
        preview_mape = 0.0
    print(f"\n  Expected PSI   : {preview_psi:.4f}  "
          f"({'TRIGGERS drift' if preview_psi > 0.20 else 'below threshold 0.20'})")
    print(f"  Expected MAPE  : {preview_mape:.4f}  "
          f"(baseline={BASELINE_MAPE:.4f}, "
          f"delta={preview_mape - BASELINE_MAPE:.4f}  "
          f"{'TRIGGERS drift' if preview_mape - BASELINE_MAPE > 0.05 else 'below threshold 0.05'})")

    # ── Step 2: seed baseline MAPE ─────────────────────────────────────────────
    print("\n[2/4] Seeding baseline MAPE into agent_decisions...")
    if no_seed:
        print("  (skipped — --no-seed flag set)")
    else:
        await _seed_baseline(store_id, item_id)

    # ── Step 3: run the full agent graph ───────────────────────────────────────
    print("\n[3/4] Running full agent graph  (monitoring → … → evaluation)...")
    print("  (DiagnosisNode and DecisionNode will call Ollama llama3;")
    print("   if Ollama is offline they fall back to rule-based heuristics)\n")

    from agents.graph import run_agent

    try:
        state = await run_agent(
            store_id=store_id,
            item_id=item_id,
            trigger="drift_alert",
        )
    except Exception as exc:
        print(f"  run_agent() raised: {exc}")
        state = {}

    # ── Print state summary ────────────────────────────────────────────────────
    print(f"\n  {'─'*60}")
    print(f"  AGENT RUN SUMMARY")
    print(f"  {'─'*60}")

    print(f"\n  MonitoringNode")
    print(f"    drift_detected  = {state.get('drift_detected')}")
    print(f"    drift_type      = {state.get('drift_type') or '—'}")
    print(f"    mape_current    = {state.get('mape_current')}")
    print(f"    mape_baseline   = {state.get('mape_baseline')}")
    print(f"    psi_score       = {state.get('psi_score')}")
    print(f"    circuit_breaker = {'OPEN' if state.get('circuit_breaker_open') else 'closed'}")

    if not state.get("drift_detected"):
        print(f"\n  ✓ No drift — graph ended at MonitoringNode (no downstream nodes ran)")
    else:
        print(f"\n  DiagnosisNode")
        print(f"    root_cause      = {state.get('root_cause') or '—'}")
        print(f"    confidence      = {state.get('diagnosis_confidence')}")
        rat = state.get("diagnosis_rationale") or ""
        print(f"    rationale       = {rat[:100]}{'…' if len(rat) > 100 else ''}")

        print(f"\n  DecisionNode")
        print(f"    action          = {state.get('recommended_action') or '—'}")
        print(f"    human_review    = {state.get('requires_human_review')}")
        rat = state.get("decision_rationale") or ""
        print(f"    rationale       = {rat[:100]}{'…' if len(rat) > 100 else ''}")
        if state.get("human_review_id"):
            print(f"    review_queue_id = {state['human_review_id']}")

        if state.get("new_model_run_id"):
            print(f"\n  TrainingNode")
            print(f"    run_id          = {state.get('new_model_run_id')}")
            print(f"    training_mode   = {state.get('training_mode')}")
            print(f"    challenger_mape = {state.get('new_model_mape')}")
            print(f"    coverage        = {state.get('new_model_coverage')}")

            print(f"\n  EvaluationNode")
            print(f"    promoted        = {state.get('promoted')}")
            print(f"    mape_improvement= {state.get('mape_improvement')}")
            summ = state.get("evaluation_summary") or ""
            print(f"    summary         = {summ[:120]}{'…' if len(summ) > 120 else ''}")
        elif not state.get("requires_human_review"):
            action = state.get("recommended_action", "")
            if action == "HALT_ALERT_DATA_QUALITY":
                print(f"\n  TrainingNode  — skipped (DATA_QUALITY halt)")
            else:
                print(f"\n  TrainingNode  — not reached "
                      f"(feature Parquet may be missing or model unavailable)")

    if state.get("error"):
        print(f"\n  ⚠  error: {state['error']}")

    # ── Step 4: audit log ──────────────────────────────────────────────────────
    print(f"\n[4/4] Reading audit log from agent_decisions...")
    await _print_audit_log(store_id, item_id)
    await _print_human_review_queue(store_id, item_id)

    # ── Cleanup ────────────────────────────────────────────────────────────────
    if keep_parquet:
        print(f"\n[parquet] kept at {FEATURES_PATH}  (--keep-parquet)")
    else:
        _remove_synthetic_rows(store_id, item_id)


# ── CLI ────────────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        prog="simulate_drift",
        description="Inject synthetic drift into the feature Parquet and run the "
                    "Demand-IQ agent graph end-to-end.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
scenarios:
  psi_drift         sales jump 4× in last 7 days → PSI > 0.20 (DATA_DRIFT)
  mape_degradation  rolling_7d_mean is stale → MAPE delta > 0.05 (CONCEPT_DRIFT)
  clean             no drift → graph exits after MonitoringNode

examples:
  cd backend
  python ../experiments/simulate_drift.py
  python ../experiments/simulate_drift.py --scenario mape_degradation
  python ../experiments/simulate_drift.py --scenario clean --no-seed
  python ../experiments/simulate_drift.py --scenario psi_drift --keep-parquet
""",
    )
    parser.add_argument(
        "--scenario",
        choices=["psi_drift", "mape_degradation", "clean"],
        default="psi_drift",
        help="drift pattern to inject (default: psi_drift)",
    )
    parser.add_argument(
        "--store-id",
        default=STORE_ID,
        help=f"M5 store identifier (default: {STORE_ID})",
    )
    parser.add_argument(
        "--item-id",
        default=ITEM_ID,
        help=f"M5 item identifier (default: {ITEM_ID})",
    )
    parser.add_argument(
        "--no-seed",
        action="store_true",
        help="skip seeding baseline MAPE (MAPE-delta check will be inactive)",
    )
    parser.add_argument(
        "--keep-parquet",
        action="store_true",
        help="do not remove synthetic rows from features Parquet after run",
    )
    args = parser.parse_args()
    asyncio.run(
        main(
            scenario=args.scenario,
            store_id=args.store_id,
            item_id=args.item_id,
            no_seed=args.no_seed,
            keep_parquet=args.keep_parquet,
        )
    )
