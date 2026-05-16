"""Agent decision log + circuit-breaker endpoints."""

import asyncio
from datetime import datetime, timezone
from fastapi import APIRouter, BackgroundTasks, Depends, Query
from pydantic import BaseModel
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from agents.safety import circuit_breaker
from api.deps import get_current_user, get_db, require_planner
from core.logging import get_logger
from core.websocket import publish_agent_event
from schemas.agent import (
    AgentDecisionRead,
    CircuitBreakerState,
    PaginatedDecisions,
)

logger = get_logger(__name__)
router = APIRouter(prefix="/api/v1/agents", tags=["agents"])


# ── Manual agent trigger ──────────────────────────────────────────────────────

class AgentRunRequest(BaseModel):
    store_id: str
    item_id: str
    trigger: str = "manual"


@router.post("/run")
async def trigger_agent_run(
    body: AgentRunRequest,
    background_tasks: BackgroundTasks,
    current_user: dict = Depends(require_planner),
) -> dict:
    """Manually trigger a monitoring → diagnosis → decision agent run (PLANNER only).

    Runs asynchronously in the background so the HTTP response returns immediately.
    Poll GET /api/v1/agents/decisions to see the audit log entries produced by this run.
    """
    from agents.graph import run_agent

    background_tasks.add_task(
        run_agent,
        store_id=body.store_id,
        item_id=body.item_id,
        trigger=body.trigger,
    )
    return {
        "status": "started",
        "store_id": body.store_id,
        "item_id": body.item_id,
        "message": "Agent run queued. Poll GET /api/v1/agents/decisions for results.",
    }


# ── Demo event simulation ─────────────────────────────────────────────────────

_SIMULATE_SEQUENCE = [
    {
        "event_type": "DRIFT_DETECTED",
        "severity": "WARNING",
        "message": "Drift detected for CA_1/FOODS_1_001_CA_1: CONCEPT_DRIFT (PSI=0.312)",
        "payload": {"store_id": "CA_1", "item_id": "FOODS_1_001_CA_1", "drift_type": "CONCEPT_DRIFT", "psi_score": 0.312, "mape_current": 0.147},
    },
    {
        "event_type": "DIAGNOSIS_COMPLETE",
        "severity": "WARNING",
        "message": "Root cause identified: PROMOTION_EFFECT (confidence=0.87) for CA_1/FOODS_1_001_CA_1",
        "payload": {"store_id": "CA_1", "item_id": "FOODS_1_001_CA_1", "root_cause": "PROMOTION_EFFECT", "confidence": 0.87, "rationale": "MAPE spike coincides with SNAP disbursement week. Demand concentrated Mon–Wed matches known SNAP purchase timing."},
    },
    {
        "event_type": "RETRAINING_STARTED",
        "severity": "INFO",
        "message": "Challenger model training started for CA_1 (trigger: drift_alert)",
        "payload": {"store_id": "CA_1", "trigger": "drift_alert", "training_mode": "incremental"},
    },
    {
        "event_type": "MODEL_PROMOTED",
        "severity": "INFO",
        "message": "Challenger promoted to champion: MAPE improved 14.7% → 9.1% (Δ−5.6pp)",
        "payload": {"store_id": "CA_1", "mape_before": 0.147, "mape_after": 0.091, "coverage": 0.81},
    },
]


async def _publish_sequence() -> None:
    """Publish the demo event sequence with realistic delays between steps."""
    delays = [0, 3, 7, 12]  # seconds after trigger
    for delay, event in zip(delays, _SIMULATE_SEQUENCE):
        await asyncio.sleep(delay)
        await publish_agent_event({
            **event,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        })


@router.post("/simulate")
async def simulate_agent_run(
    background_tasks: BackgroundTasks,
    current_user: dict = Depends(get_current_user),
) -> dict:
    """Publish a realistic demo event sequence to the WebSocket stream.

    Fires DRIFT_DETECTED → DIAGNOSIS_COMPLETE → RETRAINING_STARTED → MODEL_PROMOTED
    with realistic inter-event delays (0s, 3s, 7s, 12s). All connected WebSocket
    clients receive the events in real time. No database writes; no model changes.
    """
    background_tasks.add_task(_publish_sequence)
    return {
        "status": "started",
        "events": len(_SIMULATE_SEQUENCE),
        "message": "Demo event sequence started. Watch the WebSocket stream.",
    }


# ── Decision audit log ────────────────────────────────────────────────────────

@router.get("/decisions", response_model=PaginatedDecisions)
async def get_decisions(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    node: str | None = Query(None, description="Filter by node name"),
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
) -> PaginatedDecisions:
    """Return paginated agent decision audit log, newest first.

    Optional ?node= filter (e.g. MonitoringNode, DiagnosisNode).
    """
    offset = (page - 1) * page_size

    where = "WHERE node = :node" if node else ""
    params: dict = {"limit": page_size, "offset": offset}
    if node:
        params["node"] = node

    count_result = await db.execute(
        text(f"SELECT COUNT(*) FROM agent_decisions {where}"),
        params,
    )
    total = count_result.scalar() or 0

    rows_result = await db.execute(
        text(f"""
            SELECT id, timestamp, node, decision, rationale, root_cause,
                   outcome, mape_before, mape_after, openai_tokens_used, run_id
            FROM agent_decisions
            {where}
            ORDER BY timestamp DESC
            LIMIT :limit OFFSET :offset
        """),
        params,
    )
    rows = rows_result.fetchall()
    items = [
        AgentDecisionRead(
            id=str(r[0]),
            timestamp=r[1].isoformat(),
            node=r[2],
            decision=r[3],
            rationale=r[4],
            root_cause=r[5],
            outcome=r[6],
            mape_before=r[7],
            mape_after=r[8],
            openai_tokens_used=r[9],
            run_id=r[10],
        )
        for r in rows
    ]
    return PaginatedDecisions(items=items, total=total, page=page, page_size=page_size)


# ── Circuit breaker ───────────────────────────────────────────────────────────

@router.get("/circuit-breaker", response_model=CircuitBreakerState)
async def get_circuit_breaker(
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
) -> CircuitBreakerState:
    """Return current circuit breaker state."""
    state = await circuit_breaker.get_state(db)
    return CircuitBreakerState(
        consecutive_failures=state["consecutive_failures"],
        is_open=state["is_open"],
    )


@router.post("/circuit-breaker/reset")
async def reset_circuit_breaker(
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(require_planner),
) -> dict:
    """Manually reset the circuit breaker (PLANNER only).

    After reset, autonomous retraining resumes on the next monitoring cycle.
    """
    await circuit_breaker.reset(db)
    logger.info("Circuit breaker manually reset by %s", current_user.get("sub"))
    return {
        "status": "reset",
        "message": "Circuit breaker reset. Autonomous retraining re-enabled.",
    }
