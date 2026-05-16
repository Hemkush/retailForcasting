"""Shared DB utilities for agent node audit logging.

All nodes call save_decision() at the end of their execution.  The human
review queue is written by DecisionNode when requires_human_review=True.
"""

import json
from typing import Optional

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession


async def save_decision(
    db: AsyncSession,
    node: str,
    input_context: dict,
    decision: str,
    rationale: str = "",
    root_cause: Optional[str] = None,
    outcome: str = "COMPLETED",
    mape_before: Optional[float] = None,
    mape_after: Optional[float] = None,
    tokens_used: int = 0,
    run_id: Optional[str] = None,
) -> str:
    """Insert a row into agent_decisions; return the new UUID string."""
    result = await db.execute(
        text("""
            INSERT INTO agent_decisions
                (id, timestamp, node, input_context, decision, rationale,
                 root_cause, outcome, mape_before, mape_after,
                 openai_tokens_used, run_id)
            VALUES
                (gen_random_uuid(), NOW(),
                 :node, CAST(:ctx AS jsonb), :decision, :rationale,
                 :root_cause, :outcome, :mape_before, :mape_after,
                 :tokens_used, :run_id)
            RETURNING id
        """),
        {
            "node": node,
            "ctx": json.dumps(input_context),
            "decision": decision,
            "rationale": rationale or "",
            "root_cause": root_cause,
            "outcome": outcome,
            "mape_before": mape_before,
            "mape_after": mape_after,
            "tokens_used": tokens_used,
            "run_id": run_id,
        },
    )
    row = result.fetchone()
    return str(row[0]) if row else ""


async def save_drift_alert(
    db: AsyncSession,
    store_id: str,
    item_id: str,
    drift_type: str,
    psi_score: float,
    decision_id: Optional[str] = None,
) -> str:
    """Insert a row into drift_alerts; return the new UUID string."""
    if psi_score >= 0.25:
        severity = "HIGH"
    elif psi_score >= 0.1:
        severity = "MEDIUM"
    else:
        severity = "LOW"

    result = await db.execute(
        text("""
            INSERT INTO drift_alerts
                (id, created_at, store_id, item_id, drift_type,
                 psi_score, severity, resolved, agent_decision_id)
            VALUES
                (gen_random_uuid(), NOW(),
                 :store_id, :item_id, :drift_type,
                 :psi_score, :severity, FALSE,
                 CAST(:decision_id AS uuid))
            RETURNING id
        """),
        {
            "store_id": store_id,
            "item_id": item_id,
            "drift_type": drift_type,
            "psi_score": psi_score,
            "severity": severity,
            "decision_id": decision_id,
        },
    )
    row = result.fetchone()
    return str(row[0]) if row else ""


async def save_review_queue(
    db: AsyncSession,
    alert_type: str,
    recommendation: str,
    context: dict,
    decision_id: Optional[str] = None,
) -> str:
    """Insert a row into human_review_queue; return the new UUID string."""
    result = await db.execute(
        text("""
            INSERT INTO human_review_queue
                (id, created_at, alert_type, agent_recommendation,
                 context, status, decision_id)
            VALUES
                (gen_random_uuid(), NOW(),
                 :alert_type, :rec,
                 CAST(:ctx AS jsonb), 'PENDING',
                 CAST(:decision_id AS uuid))
            RETURNING id
        """),
        {
            "alert_type": alert_type,
            "rec": recommendation,
            "ctx": json.dumps(context),
            "decision_id": decision_id,
        },
    )
    row = result.fetchone()
    return str(row[0]) if row else ""
