"""Prefect scheduled flows for monitoring, ingestion, and feature pipelines.

Scheduling
----------
Run this module directly to start a local Prefect serve loop:

    python -m pipelines.prefect_flows

Or deploy to a Prefect server:

    prefect deployment build pipelines/prefect_flows.py:hourly_monitor_flow \
        --name demand-iq-hourly --interval 3600
    prefect deployment apply hourly_monitor_flow-deployment.yaml
    prefect agent start -q default

Flow order per tick
-------------------
  ingest_task  →  feature_task  →  fetch_active_pairs_task
      └──  run_monitoring_for_pair (one Prefect task per store-item pair)
              └──  log_run_to_mlflow (aggregate metrics)
"""

import asyncio
import logging
from datetime import timedelta
from typing import List, Tuple

import mlflow
from prefect import flow, task

logger = logging.getLogger(__name__)


# ── Ingest & feature tasks (stubs — Phase 2 wires real implementations) ───────

@task(name="ingest-m5", retries=2, retry_delay_seconds=30)
def ingest_task() -> None:
    """Load latest M5 data and publish to Kafka."""
    # TODO: call m5_loader.load_m5_to_parquet()
    # TODO: call kafka_producer.simulate_sales_stream()
    logger.info("[prefect] ingest_task running")


@task(name="build-features", retries=2, retry_delay_seconds=30)
def feature_task() -> None:
    """Run feature engineering and validate outputs."""
    # TODO: call engineering.build_features()
    # TODO: call validation.validate_feature_parquet("data/features/m5_features.parquet")
    # TODO: call feature_store.materialize_features()
    logger.info("[prefect] feature_task running")


# ── Monitoring tasks ───────────────────────────────────────────────────────────

@task(name="fetch-active-pairs", retries=1)
def fetch_active_pairs_task() -> List[Tuple[str, str]]:
    """Return distinct (store_id, item_id) pairs that have existing agent decisions.

    Falls back to an empty list if the DB is unreachable; the flow will skip
    monitoring gracefully rather than crashing.
    """
    async def _fetch() -> List[Tuple[str, str]]:
        from sqlalchemy import text

        from core.database import AsyncSessionLocal

        async with AsyncSessionLocal() as db:
            result = await db.execute(
                text("""
                    SELECT DISTINCT
                        input_context->>'store_id' AS store_id,
                        input_context->>'item_id'  AS item_id
                    FROM agent_decisions
                    WHERE input_context->>'store_id' IS NOT NULL
                      AND input_context->>'item_id'  IS NOT NULL
                    ORDER BY 1, 2
                    LIMIT 500
                """)
            )
            return [(str(r[0]), str(r[1])) for r in result.fetchall()]

    try:
        return asyncio.run(_fetch())
    except Exception as exc:
        logger.error("[prefect] fetch_active_pairs_task failed: %s", exc)
        return []


@task(name="monitor-pair", retries=1)
def run_monitoring_for_pair(store_id: str, item_id: str) -> dict:
    """Run the full agent graph for one store-item pair.

    Returns a summary dict that log_run_to_mlflow aggregates.
    Uses asyncio.run() because Prefect tasks run in a thread pool by default.
    """
    async def _run() -> dict:
        from agents.graph import run_agent

        result = await run_agent(
            store_id=store_id, item_id=item_id, trigger="scheduled"
        )
        return {
            "store_id": store_id,
            "item_id": item_id,
            "drift_detected": result.get("drift_detected", False),
            "promoted": result.get("promoted", False),
            "requires_human_review": result.get("requires_human_review", False),
            "mape_improvement": result.get("mape_improvement"),
            "error": result.get("error"),
        }

    try:
        return asyncio.run(_run())
    except Exception as exc:
        logger.error(
            "[prefect] monitoring failed for %s/%s: %s", store_id, item_id, exc
        )
        return {
            "store_id": store_id,
            "item_id": item_id,
            "drift_detected": False,
            "promoted": False,
            "requires_human_review": False,
            "mape_improvement": None,
            "error": str(exc),
        }


@task(name="log-to-mlflow")
def log_run_to_mlflow(results: List[dict]) -> None:
    """Write aggregate monitoring run metrics to MLflow."""
    from core.config import settings

    mlflow.set_tracking_uri(settings.mlflow_tracking_uri)
    mlflow.set_experiment(settings.mlflow_experiment_name)

    total = len(results)
    drifted = sum(1 for r in results if r.get("drift_detected"))
    promoted = sum(1 for r in results if r.get("promoted"))
    review_needed = sum(1 for r in results if r.get("requires_human_review"))
    errors = sum(1 for r in results if r.get("error"))

    with mlflow.start_run(run_name="prefect_hourly_monitor"):
        mlflow.set_tags({
            "triggered_by": "prefect_schedule",
            "flow": "demand-iq-hourly-monitor",
        })
        mlflow.log_metrics({
            "pairs_checked": float(total),
            "drift_detected": float(drifted),
            "models_promoted": float(promoted),
            "human_review_needed": float(review_needed),
            "errors": float(errors),
        })

    logger.info(
        "[prefect] Monitor run complete: %d pairs checked, %d drifted, "
        "%d promoted, %d human-review, %d errors",
        total, drifted, promoted, review_needed, errors,
    )


# ── Top-level flow ─────────────────────────────────────────────────────────────

@flow(name="demand-iq-hourly-monitor", log_prints=True)
def hourly_monitor_flow() -> None:
    """Scheduled every 60 minutes: ingest → features → monitor all pairs → log."""
    ingest_task()
    feature_task()

    pairs = fetch_active_pairs_task()
    if not pairs:
        logger.warning("[prefect] No active store-item pairs found — skipping monitoring")
        return

    logger.info("[prefect] Monitoring %d store-item pairs", len(pairs))
    results = [
        run_monitoring_for_pair(store_id, item_id)
        for store_id, item_id in pairs
    ]
    log_run_to_mlflow(results)


if __name__ == "__main__":
    # Local serve loop — Prefect will keep this running and fire every 60 min.
    # For production, build and deploy a deployment instead.
    hourly_monitor_flow.serve(
        name="demand-iq-hourly-monitor",
        interval=timedelta(minutes=60),
    )
