"""Human review queue endpoints (PLANNER only for mutations).

On approval the DecisionNode's recommended action is executed autonomously:
  training_node() → evaluation_node() run as a FastAPI BackgroundTask so the
  HTTP response returns immediately and the retrain happens in the background.

On rejection the item is closed with no model change.
"""

from typing import List

from fastapi import APIRouter, BackgroundTasks, Depends
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from agents.state import AgentState
from api.deps import get_db, require_planner
from core.exceptions import NotFoundException
from core.logging import get_logger
from schemas.agent import ReviewQueueAction, ReviewQueueItem

logger = get_logger(__name__)
router = APIRouter(prefix="/api/v1/review-queue", tags=["review_queue"])


# ── Helpers ───────────────────────────────────────────────────────────────────

async def _get_item_or_404(item_id: str, db: AsyncSession) -> dict:
    result = await db.execute(
        text("""
            SELECT id, created_at, alert_type, agent_recommendation, context, status
            FROM human_review_queue
            WHERE id = CAST(:id AS uuid)
        """),
        {"id": item_id},
    )
    row = result.fetchone()
    if row is None:
        raise NotFoundException("Review queue item")
    return {
        "id": str(row[0]),
        "created_at": row[1].isoformat(),
        "alert_type": row[2],
        "agent_recommendation": row[3],
        "context": row[4],
        "status": row[5],
    }


async def _run_approved_training(item: dict, reviewer_id: str) -> None:
    """Execute training + evaluation for a human-approved review item.

    Builds a minimal AgentState from the review queue context, bypassing
    monitoring / diagnosis / decision — those already ran and produced the
    recommendation that was just approved.
    """
    ctx = item.get("context") or {}
    state: AgentState = {
        "store_id": ctx.get("store_id", ""),
        "item_id": ctx.get("item_id", ""),
        "trigger": "manual",
        "mape_current": ctx.get("mape_current"),
        "mape_baseline": ctx.get("mape_baseline"),
        "drift_detected": True,
        "drift_type": None,
        "psi_score": ctx.get("psi_score"),
        "root_cause": ctx.get("root_cause"),
        "diagnosis_confidence": None,
        "diagnosis_rationale": None,
        "recommended_action": ctx.get("recommended_action", "RETRAIN_FULL"),
        "requires_human_review": False,   # already approved
        "decision_rationale": f"Approved by reviewer {reviewer_id}",
        "new_model_run_id": None,
        "new_model_mape": None,
        "new_model_coverage": None,
        "training_mode": None,
        "promoted": False,
        "evaluation_summary": None,
        "mape_improvement": None,
        "llm_tokens_used": 0,
        "error": None,
        "circuit_breaker_open": False,
        "human_review_id": item["id"],
    }
    try:
        from agents.nodes.training import training_node
        from agents.nodes.evaluation import evaluation_node
        trained_state = await training_node(state)
        await evaluation_node(trained_state)
        logger.info(
            "Approved training completed for review item %s (store=%s item=%s)",
            item["id"],
            ctx.get("store_id"),
            ctx.get("item_id"),
        )
    except Exception as exc:
        logger.error(
            "Approved training failed for review item %s: %s", item["id"], exc
        )


# ── Endpoints ─────────────────────────────────────────────────────────────────

@router.get("", response_model=List[ReviewQueueItem])
async def list_queue(
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(require_planner),
) -> List[ReviewQueueItem]:
    """Return all PENDING human review items, newest first."""
    result = await db.execute(
        text("""
            SELECT id, created_at, alert_type, agent_recommendation, context, status
            FROM human_review_queue
            WHERE status = 'PENDING'
            ORDER BY created_at DESC
        """)
    )
    rows = result.fetchall()
    return [
        ReviewQueueItem(
            id=str(r[0]),
            created_at=r[1].isoformat(),
            alert_type=r[2],
            agent_recommendation=r[3],
            context=r[4],
            status=r[5],
        )
        for r in rows
    ]


@router.post("/{item_id}/approve")
async def approve_item(
    item_id: str,
    body: ReviewQueueAction,
    background_tasks: BackgroundTasks,
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(require_planner),
) -> dict:
    """Approve a review queue item; schedule shadow retraining in the background."""
    item = await _get_item_or_404(item_id, db)
    if item["status"] != "PENDING":
        return {"status": item["status"], "id": item_id, "message": "Item already actioned"}

    await db.execute(
        text("""
            UPDATE human_review_queue
            SET status       = 'APPROVED',
                reviewed_by  = CAST(:uid AS uuid),
                reviewed_at  = NOW(),
                reviewer_notes = :notes
            WHERE id = CAST(:id AS uuid)
        """),
        {
            "uid": current_user.get("sub", ""),
            "notes": body.notes or "",
            "id": item_id,
        },
    )
    await db.commit()

    background_tasks.add_task(
        _run_approved_training, item, current_user.get("sub", "")
    )

    logger.info("Review item %s approved by %s", item_id, current_user.get("sub"))
    return {"status": "approved", "id": item_id, "training_scheduled": True}


@router.post("/{item_id}/reject")
async def reject_item(
    item_id: str,
    body: ReviewQueueAction,
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(require_planner),
) -> dict:
    """Reject a review queue item; no model change is triggered."""
    item = await _get_item_or_404(item_id, db)
    if item["status"] != "PENDING":
        return {"status": item["status"], "id": item_id, "message": "Item already actioned"}

    await db.execute(
        text("""
            UPDATE human_review_queue
            SET status       = 'REJECTED',
                reviewed_by  = CAST(:uid AS uuid),
                reviewed_at  = NOW(),
                reviewer_notes = :notes
            WHERE id = CAST(:id AS uuid)
        """),
        {
            "uid": current_user.get("sub", ""),
            "notes": body.notes or "",
            "id": item_id,
        },
    )
    await db.commit()

    logger.info("Review item %s rejected by %s", item_id, current_user.get("sub"))
    return {"status": "rejected", "id": item_id}
