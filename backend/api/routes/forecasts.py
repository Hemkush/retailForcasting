"""Forecast and accuracy endpoints."""

import json
from datetime import date, datetime, timedelta, timezone
from typing import Any, AsyncGenerator, Dict, List, Optional

from fastapi import APIRouter, Depends, Query
from fastapi.responses import StreamingResponse
from langchain_core.messages import HumanMessage
from langchain_openai import ChatOpenAI
from pydantic import BaseModel
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from api.deps import get_current_user, get_db
from core.config import settings
from core.logging import get_logger
from schemas.forecast import AccuracyMetric, AccuracyResponse, ForecastPoint, ForecastResponse

logger = get_logger(__name__)
router = APIRouter(prefix="/api/v1/forecasts", tags=["forecasts"])


class NarrativeRequest(BaseModel):
    store_id: str
    item_id: str
    horizon: int
    forecast_avg: float
    forecast_min: float
    forecast_max: float
    trend: str            # "upward" | "downward" | "stable"
    ci_width_avg: float
    mape: Optional[float] = None
    model_name: str = "lightgbm_global"
    override_count: int = 0


@router.get("", response_model=ForecastResponse)
async def get_forecasts(
    store_id: str,
    item_id: str,
    horizon: int = Query(28, ge=1, le=90, description="Days ahead to forecast"),
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
) -> ForecastResponse:
    """Return horizon days of forecast points for a store-item pair.

    PLANNER manual overrides take precedence over model forecasts for matching dates.
    The response includes the model name and an is_override flag on each point.
    """
    today = date.today()
    end_date = today + timedelta(days=horizon)

    result = await db.execute(
        text("""
            SELECT
                f.forecast_date,
                f.forecast,
                f.lower_80,
                f.upper_80,
                f.model_name,
                o.override_value
            FROM model_forecasts f
            LEFT JOIN forecast_overrides o
                ON  o.store_id      = f.store_id
                AND o.item_id       = f.item_id
                AND o.override_date = f.forecast_date
            WHERE f.store_id      = :store_id
              AND f.item_id       = :item_id
              AND f.forecast_date BETWEEN :start AND :end
            ORDER BY f.forecast_date
        """),
        {"store_id": store_id, "item_id": item_id, "start": today, "end": end_date},
    )
    rows = result.fetchall()
    points = [
        ForecastPoint(
            date=r[0],
            forecast=float(r[5]) if r[5] is not None else float(r[1]),
            lower_80=float(r[2]),
            upper_80=float(r[3]),
            model=r[4],
            is_override=r[5] is not None,
        )
        for r in rows
    ]
    return ForecastResponse(item_id=item_id, store_id=store_id, forecasts=points)


@router.get("/actuals", response_model=List[Dict[str, Any]])
async def get_actuals(
    store_id: str,
    item_id: str,
    days: int = Query(28, ge=1, le=90, description="Look-back window in days"),
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
) -> List[Dict[str, Any]]:
    """Return recent actual sales values for a store-item pair.

    Used by the PLANNER override panel to show historical context before submitting
    a manual override. Returns empty list gracefully if the daily_sales table is not
    yet populated (e.g., before M5 ingestion is complete).
    """
    since = date.today() - timedelta(days=days)
    try:
        result = await db.execute(
            text("""
                SELECT sale_date, units_sold
                FROM daily_sales
                WHERE store_id = :store_id
                  AND item_id  = :item_id
                  AND sale_date >= :since
                ORDER BY sale_date DESC
                LIMIT :lim
            """),
            {"store_id": store_id, "item_id": item_id, "since": since, "lim": days},
        )
        rows = result.fetchall()
        return [{"date": str(r[0]), "actual": float(r[1])} for r in rows]
    except Exception:
        return []


@router.get("/accuracy", response_model=AccuracyResponse)
async def get_accuracy(
    store_id: Optional[str] = None,
    item_id: Optional[str] = None,
    days: int = Query(30, ge=1, le=365, description="Look-back window in days"),
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
) -> AccuracyResponse:
    """Return MAPE and bias aggregated per store-item from recent agent decisions.

    bias = avg(mape_after - mape_before) across decisions that triggered retraining.
    Negative bias means accuracy improved after retraining.
    """
    since = datetime.now(timezone.utc) - timedelta(days=days)

    clauses = ["timestamp >= :since", "mape_before IS NOT NULL"]
    params: dict = {"since": since}
    if store_id:
        clauses.append("input_context->>'store_id' = :store_id")
        params["store_id"] = store_id
    if item_id:
        clauses.append("input_context->>'item_id' = :item_id")
        params["item_id"] = item_id

    where = "WHERE " + " AND ".join(clauses)

    result = await db.execute(
        text(f"""
            SELECT
                input_context->>'store_id'                                AS store_id,
                input_context->>'item_id'                                 AS item_id,
                AVG(mape_before)                                          AS mape,
                AVG(mape_after - mape_before)
                    FILTER (WHERE mape_after IS NOT NULL)                 AS bias,
                COUNT(*)                                                  AS n_samples
            FROM agent_decisions
            {where}
            GROUP BY 1, 2
            ORDER BY 1, 2
        """),
        params,
    )
    rows = result.fetchall()
    metrics = [
        AccuracyMetric(
            store_id=r[0],
            item_id=r[1],
            mape=round(float(r[2]), 4),
            bias=round(float(r[3]) if r[3] is not None else 0.0, 4),
            n_samples=int(r[4]),
        )
        for r in rows
    ]
    return AccuracyResponse(
        metrics=metrics,
        computed_at=datetime.now(timezone.utc).isoformat(),
    )


@router.post("/narrative")
async def get_forecast_narrative(
    body: NarrativeRequest,
    current_user: dict = Depends(get_current_user),
) -> StreamingResponse:
    """Stream a 2-3 sentence AI narrative interpreting the current forecast.

    All forecast summary stats are sent by the client (already computed from
    the forecast response) to avoid a redundant DB round-trip.
    """
    async def generate() -> AsyncGenerator[str, None]:
        try:
            category = body.item_id.split("_")[0] if "_" in body.item_id else body.item_id
            state_map = {"CA": "California", "TX": "Texas", "WI": "Wisconsin"}
            state = state_map.get(body.store_id[:2], body.store_id)

            uncertainty = (
                "high"     if body.ci_width_avg > body.forecast_avg * 0.5 else
                "moderate" if body.ci_width_avg > body.forecast_avg * 0.25 else
                "low"
            )
            mape_str = (
                f"{body.mape * 100:.1f}% (within target)" if body.mape and body.mape < 0.15 else
                f"{body.mape * 100:.1f}% (above target — monitor closely)" if body.mape else
                "not yet available"
            )
            override_note = (
                f" {body.override_count} manual override(s) are active for this series." if body.override_count else ""
            )

            prompt = (
                f"You are a demand forecasting analyst at a retail supply chain company. "
                f"Write a concise 2-3 sentence narrative for a supply chain manager. "
                f"Be specific with numbers. Cover: expected demand level, trend, uncertainty, and one actionable insight "
                f"(inventory positioning or reorder timing). Do not use headers or bullet points.\n\n"
                f"Forecast context:\n"
                f"- Store: {body.store_id} ({state}), Item: {body.item_id} (category: {category})\n"
                f"- Horizon: {body.horizon} days\n"
                f"- Avg daily demand: {body.forecast_avg:.1f} units "
                f"(range: {body.forecast_min:.1f}–{body.forecast_max:.1f} units/day)\n"
                f"- Trend: {body.trend} over the period\n"
                f"- 80% confidence interval width: {body.ci_width_avg:.1f} units/day ({uncertainty} uncertainty)\n"
                f"- Model MAPE: {mape_str}\n"
                f"- Model: {body.model_name}{override_note}"
            )

            llm = ChatOpenAI(
                model="gpt-4o-mini",
                api_key=settings.openai_api_key,
                base_url="https://us.api.openai.com/v1",
                temperature=0.3,
                streaming=True,
            )

            async for chunk in llm.astream([HumanMessage(prompt)]):
                if chunk.content:
                    yield f"data: {json.dumps({'type': 'token', 'content': chunk.content})}\n\n"

            yield f"data: {json.dumps({'type': 'done'})}\n\n"

        except Exception as exc:
            logger.exception("Narrative generation failed for %s/%s", body.store_id, body.item_id)
            yield f"data: {json.dumps({'type': 'error', 'message': str(exc)})}\n\n"

    return StreamingResponse(
        generate(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )
