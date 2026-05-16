"""Business KPI endpoints — aggregates across the operational DB."""

from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, Query
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from api.deps import get_current_user, get_db

router = APIRouter(prefix="/api/v1/kpis", tags=["kpis"])

_PERIOD_DAYS = {"7d": 7, "14d": 14, "30d": 30, "60d": 60, "90d": 90}


@router.get("")
async def get_kpis(
    period: str = Query("30d", description="Look-back window: 7d | 14d | 30d | 60d | 90d"),
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
) -> dict:
    """Return operational KPIs for the look-back period.

    Metrics are derived entirely from the operational DB — no external calls.
    Includes MAPE trend, retraining activity, review queue summary, and override counts.
    """
    days = _PERIOD_DAYS.get(period, 30)
    since = datetime.now(timezone.utc) - timedelta(days=days)
    end_ts = datetime.now(timezone.utc)

    # Agent decision aggregates
    ad_result = await db.execute(
        text("""
            SELECT
                AVG(mape_before)                                                AS mape_avg,
                COUNT(*)                                                        AS decisions_total,
                SUM(CASE WHEN outcome    = 'COMPLETED'            THEN 1 END)  AS retrains,
                SUM(CASE WHEN decision   = 'HUMAN_REVIEW_REQUIRED' THEN 1 END) AS routed_to_human
            FROM agent_decisions
            WHERE timestamp BETWEEN :since AND :end
        """),
        {"since": since, "end": end_ts},
    )
    ad = ad_result.fetchone()

    # Per-store MAPE breakdown
    store_result = await db.execute(
        text("""
            SELECT
                input_context->>'store_id' AS store_id,
                ROUND(AVG(mape_before)::numeric, 4) AS mape
            FROM agent_decisions
            WHERE timestamp BETWEEN :since AND :end
              AND mape_before IS NOT NULL
              AND input_context->>'store_id' IS NOT NULL
            GROUP BY 1
            ORDER BY 1
        """),
        {"since": since, "end": end_ts},
    )
    mape_by_store = {
        r[0]: float(r[1])
        for r in store_result.fetchall()
        if r[0] is not None
    }

    # Drift events
    drift_count = (await db.execute(
        text("SELECT COUNT(*) FROM drift_alerts WHERE created_at BETWEEN :since AND :end"),
        {"since": since, "end": end_ts},
    )).scalar() or 0

    # Manual overrides
    override_count = (await db.execute(
        text("SELECT COUNT(*) FROM forecast_overrides WHERE created_at BETWEEN :since AND :end"),
        {"since": since, "end": end_ts},
    )).scalar() or 0

    # Human review queue activity
    rq_result = await db.execute(
        text("""
            SELECT
                COUNT(*)                                              AS total,
                SUM(CASE WHEN status = 'APPROVED' THEN 1 END)        AS approved,
                SUM(CASE WHEN status = 'REJECTED' THEN 1 END)        AS rejected,
                SUM(CASE WHEN status = 'PENDING'  THEN 1 END)        AS pending
            FROM human_review_queue
            WHERE created_at BETWEEN :since AND :end
        """),
        {"since": since, "end": end_ts},
    )
    rq = rq_result.fetchone()

    return {
        "period": period,
        "window": {"start": since.isoformat(), "end": end_ts.isoformat()},
        "mape_avg": round(float(ad[0]), 4) if ad[0] else None,
        "mape_by_store": mape_by_store,
        "agent_decisions": int(ad[1] or 0),
        "models_retrained": int(ad[2] or 0),
        "human_review_routed": int(ad[3] or 0),
        "drift_events": int(drift_count),
        "overrides_applied": int(override_count),
        "review_queue": {
            "total": int(rq[0] or 0),
            "approved": int(rq[1] or 0),
            "rejected": int(rq[2] or 0),
            "pending": int(rq[3] or 0),
        },
    }
