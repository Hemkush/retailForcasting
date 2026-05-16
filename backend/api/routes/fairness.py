"""Fairness and bias monitoring endpoints.

Exposes per-store MAPE disparity, per-category MAPE disparity, and a
temporal fairness trend — all derived from agent_decisions audit logs.

These metrics satisfy Responsible AI requirements: detecting whether the
forecasting model systematically underperforms for specific stores or
product categories (FOODS, HOBBIES, HOUSEHOLD).
"""

from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, Query
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from api.deps import get_current_user, get_db
from monitoring.fairness import (
    compute_category_fairness,
    compute_store_fairness,
    compute_temporal_fairness,
    overall_fairness_rating,
)

router = APIRouter(prefix="/api/v1/fairness", tags=["fairness"])

_PERIOD_DAYS = {"7d": 7, "14d": 14, "30d": 30, "60d": 60, "90d": 90}

# M5 categories extracted from item_id prefix
_M5_CATEGORIES = ("FOODS", "HOBBIES", "HOUSEHOLD")


@router.get("")
async def get_fairness_metrics(
    period: str = Query("30d", description="Look-back window: 7d | 14d | 30d | 60d | 90d"),
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
) -> dict:
    """Return bias and fairness metrics for the forecasting model.

    Computes:
    - Per-store MAPE disparity (fairness score = max / mean)
    - Per-category MAPE disparity (FOODS vs HOBBIES vs HOUSEHOLD)
    - Weekly fairness trend (how equitable the model has been over time)
    - Overall fairness rating (EXCELLENT / GOOD / FAIR / POOR)

    All metrics are derived from the agent_decisions audit table — no
    external data sources required.
    """
    days = _PERIOD_DAYS.get(period, 30)
    since = datetime.now(timezone.utc) - timedelta(days=days)
    end_ts = datetime.now(timezone.utc)

    # ── Per-store MAPE ────────────────────────────────────────────────────────
    store_rows = await db.execute(
        text("""
            SELECT
                input_context->>'store_id'        AS store_id,
                ROUND(AVG(mape_before)::numeric, 5) AS mean_mape
            FROM agent_decisions
            WHERE timestamp   BETWEEN :since AND :end
              AND mape_before IS NOT NULL
              AND input_context->>'store_id' IS NOT NULL
            GROUP BY 1
            ORDER BY 1
        """),
        {"since": since, "end": end_ts},
    )
    mape_by_store: dict[str, float] = {
        r[0]: float(r[1])
        for r in store_rows.fetchall()
        if r[0] is not None and r[1] is not None
    }

    # ── Per-category MAPE ─────────────────────────────────────────────────────
    # item_id format: FOODS_1_001_CA_1 → category = SPLIT_PART(..., '_', 1)
    category_rows = await db.execute(
        text("""
            SELECT
                SPLIT_PART(input_context->>'item_id', '_', 1)  AS category,
                ROUND(AVG(mape_before)::numeric, 5)             AS mean_mape
            FROM agent_decisions
            WHERE timestamp   BETWEEN :since AND :end
              AND mape_before IS NOT NULL
              AND input_context->>'item_id' IS NOT NULL
              AND SPLIT_PART(input_context->>'item_id', '_', 1)
                    IN ('FOODS', 'HOBBIES', 'HOUSEHOLD')
            GROUP BY 1
            ORDER BY 1
        """),
        {"since": since, "end": end_ts},
    )
    mape_by_category: dict[str, float] = {
        r[0]: float(r[1])
        for r in category_rows.fetchall()
        if r[0] is not None and r[1] is not None
    }

    # ── Weekly fairness trend ─────────────────────────────────────────────────
    weekly_rows = await db.execute(
        text("""
            SELECT
                TO_CHAR(DATE_TRUNC('week', timestamp), 'YYYY-MM-DD') AS week,
                ROUND(AVG(mape_before)::numeric, 5)                  AS mean_mape,
                ROUND(MAX(mape_before)::numeric, 5)                  AS max_mape
            FROM agent_decisions
            WHERE timestamp   BETWEEN :since AND :end
              AND mape_before IS NOT NULL
            GROUP BY 1
            ORDER BY 1
        """),
        {"since": since, "end": end_ts},
    )
    temporal_rows = [
        (r[0], r[1], r[2])
        for r in weekly_rows.fetchall()
        if r[0] is not None
    ]

    # ── Total decisions in window (for context) ───────────────────────────────
    total_decisions = (await db.execute(
        text("""
            SELECT COUNT(*)
            FROM agent_decisions
            WHERE timestamp BETWEEN :since AND :end
        """),
        {"since": since, "end": end_ts},
    )).scalar() or 0

    # ── Compute fairness metrics ──────────────────────────────────────────────
    store_fairness = compute_store_fairness(mape_by_store)
    category_fairness = compute_category_fairness(mape_by_category)
    temporal_fairness = compute_temporal_fairness(temporal_rows)

    rating = overall_fairness_rating(
        store_fairness.get("fairness_score"),
        category_fairness.get("fairness_score"),
    )

    return {
        "period": period,
        "window": {"start": since.isoformat(), "end": end_ts.isoformat()},
        "total_decisions_analyzed": int(total_decisions),
        "overall_rating": rating,
        "store_fairness": store_fairness,
        "category_fairness": category_fairness,
        "temporal_fairness": temporal_fairness,
        "methodology": {
            "fairness_score_formula": "max_group_mape / mean_group_mape",
            "fairness_score_interpretation": {
                "< 1.2": "EXCELLENT — model treats all groups equitably",
                "1.2 – 1.5": "GOOD — minor disparity, within acceptable range",
                "1.5 – 2.0": "FAIR — noticeable disparity, monitor closely",
                "> 2.0": "POOR — severe bias detected, retraining recommended",
            },
            "outlier_detection": "Stores with MAPE > mean + 1.5σ are flagged as outliers",
            "data_source": "agent_decisions audit table — mape_before column",
            "pii_statement": "M5 dataset contains no personally identifiable information",
        },
    }
