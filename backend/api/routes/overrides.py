"""Forecast override endpoints — mutations require PLANNER role."""

import json
import re
from datetime import date
from typing import List, Optional

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query
from langchain_core.messages import HumanMessage
from langchain_openai import ChatOpenAI
from pydantic import BaseModel
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from api.deps import get_current_user, get_db, require_planner
from core.config import settings
from core.database import AsyncSessionLocal
from core.logging import get_logger
from schemas.forecast import OverrideCreate, OverrideRead

logger = get_logger(__name__)
router = APIRouter(prefix="/api/v1/overrides", tags=["overrides"])


class AdvisorRequest(BaseModel):
    store_id: str
    item_id: str
    override_date: date
    proposed_value: float
    model_forecast: float
    reason: str

_VALID_REASONS = {"PROMO_NOT_IN_DATA", "LOCAL_KNOWLEDGE", "SUPPLY_CONSTRAINT", "OTHER"}


@router.post("/advisor")
async def get_override_advice(
    body: AdvisorRequest,
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(require_planner),
) -> dict:
    """AI analysis of a proposed override vs. historical similar overrides.

    Queries completed overrides (with known actuals) for the same reason code and
    state prefix, computes the percentile of the proposed lift, then asks GPT-4o-mini
    for a concise recommendation with a HIGH/MEDIUM/LOW confidence rating.
    """
    state_prefix = body.store_id[:2]  # CA, TX, WI
    proposed_lift = (
        (body.proposed_value - body.model_forecast) / body.model_forecast * 100
        if body.model_forecast > 0
        else 0.0
    )

    result = await db.execute(
        text("""
            SELECT model_forecast, override_value, override_mape, model_mape
            FROM forecast_overrides
            WHERE reason        = :reason
              AND store_id LIKE :state_pattern
              AND actual_value  IS NOT NULL
              AND model_forecast > 0
            ORDER BY created_at DESC
            LIMIT 50
        """),
        {"reason": body.reason, "state_pattern": f"{state_prefix}%"},
    )
    rows = result.fetchall()

    lifts: list[float] = []
    mape_deltas: list[float] = []
    for r in rows:
        if r[0] and r[0] > 0:
            lifts.append((r[1] - r[0]) / r[0] * 100)
        if r[2] is not None and r[3] is not None:
            mape_deltas.append(float(r[2]) - float(r[3]))

    avg_lift = sum(lifts) / len(lifts) if lifts else None
    percentile: float | None = None
    if lifts:
        below = sum(1 for lft in lifts if lft < proposed_lift)
        percentile = below / len(lifts) * 100

    if lifts:
        avg_delta = sum(mape_deltas) / len(mape_deltas) if mape_deltas else None
        history_text = (
            f"{len(lifts)} completed {body.reason} override(s) in {state_prefix} stores: "
            f"avg lift {avg_lift:+.1f}%, proposed lift {proposed_lift:+.1f}% "
            f"(~{percentile:.0f}th percentile)."
        )
        if avg_delta is not None:
            direction = "worse than" if avg_delta > 0 else "better than"
            history_text += (
                f" Override accuracy historically {direction} model "
                f"by {abs(avg_delta) * 100:.1f} pp MAPE."
            )
    else:
        history_text = (
            f"No completed {body.reason} overrides in {state_prefix} stores with "
            f"known actuals yet. Proposed lift: {proposed_lift:+.1f}% from model."
        )

    prompt = (
        "You are a demand forecasting expert reviewing a PLANNER's manual override request. "
        "Give a concise, data-driven recommendation.\n\n"
        "Override details:\n"
        f"- Store: {body.store_id}, Item: {body.item_id}, Date: {body.override_date}\n"
        f"- Model forecast: {body.model_forecast:.1f} units\n"
        f"- Proposed override: {body.proposed_value:.1f} units ({proposed_lift:+.1f}%)\n"
        f"- Reason code: {body.reason}\n"
        f"- Historical context: {history_text}\n\n"
        "Respond ONLY with valid JSON, no markdown:\n"
        '{"confidence": "HIGH|MEDIUM|LOW", "recommendation": "2-3 sentences with specific numbers"}\n\n'
        "HIGH = change well-supported by history or normal magnitude. "
        "MEDIUM = larger than average or limited history. "
        "LOW = extreme percentile (>85th or <15th) or no data support."
    )

    confidence = "MEDIUM"
    recommendation = "AI advisor is unavailable — check that OPENAI_API_KEY is set."
    try:
        llm = ChatOpenAI(
            model="gpt-4o-mini",
            api_key=settings.openai_api_key,
            base_url="https://us.api.openai.com/v1",
            temperature=0,
            max_tokens=300,
        )
        resp = await llm.ainvoke([HumanMessage(content=prompt)])
        content = resp.content.strip()
        json_match = re.search(r"\{.*\}", content, re.DOTALL)
        if json_match:
            parsed = json.loads(json_match.group())
            confidence = parsed.get("confidence", "MEDIUM")
            recommendation = parsed.get("recommendation", content)
        else:
            recommendation = content
    except Exception:
        logger.exception("Override advisor LLM call failed for %s/%s", body.store_id, body.item_id)

    return {
        "recommendation": recommendation,
        "confidence": confidence,
        "percentile": round(percentile, 1) if percentile is not None else None,
        "avg_lift_pct": round(avg_lift, 1) if avg_lift is not None else None,
        "sample_count": len(lifts),
    }


async def _tag_for_priority_retraining(
    store_id: str, item_id: str, override_date: object
) -> None:
    """Insert a synthetic agent_decisions row so the next Prefect cycle prioritises this item."""
    async with AsyncSessionLocal() as session:
        try:
            await session.execute(
                text("""
                    INSERT INTO agent_decisions
                        (node, input_context, decision, outcome, rationale)
                    VALUES (
                        'OverrideSignal',
                        CAST(:ctx AS jsonb),
                        'PRIORITY_RETRAIN',
                        'PENDING',
                        :rationale
                    )
                """),
                {
                    "ctx": json.dumps({
                        "store_id": store_id,
                        "item_id": item_id,
                        "override_date": str(override_date),
                        "source": "planner_override",
                    }),
                    "rationale": (
                        f"PLANNER manual override submitted for {store_id}/{item_id} "
                        f"on {override_date}. Tagged for priority retraining."
                    ),
                },
            )
            await session.commit()
        except Exception:
            await session.rollback()


@router.post("", response_model=OverrideRead, status_code=201)
async def create_override(
    body: OverrideCreate,
    background_tasks: BackgroundTasks,
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(require_planner),
) -> OverrideRead:
    """Submit a manual forecast override for a specific date. PLANNER role required.

    After the row is committed, a background task inserts a priority-retrain signal
    into agent_decisions so the next Prefect monitoring cycle picks this item up first.
    """
    if body.reason not in _VALID_REASONS:
        raise HTTPException(
            status_code=422,
            detail=f"reason must be one of: {', '.join(sorted(_VALID_REASONS))}",
        )

    forecast_result = await db.execute(
        text("""
            SELECT forecast FROM model_forecasts
            WHERE store_id = :store_id AND item_id = :item_id
              AND forecast_date = :dt
            LIMIT 1
        """),
        {"store_id": body.store_id, "item_id": body.item_id, "dt": body.override_date},
    )
    mf_row = forecast_result.fetchone()
    model_forecast = float(mf_row[0]) if mf_row else 0.0

    result = await db.execute(
        text("""
            INSERT INTO forecast_overrides
                (item_id, store_id, override_date, model_forecast,
                 override_value, reason, notes, created_by)
            VALUES (:item_id, :store_id, :dt, :mf, :ov, :reason, :notes,
                    CAST(:uid AS uuid))
            RETURNING id, created_at
        """),
        {
            "item_id": body.item_id,
            "store_id": body.store_id,
            "dt": body.override_date,
            "mf": model_forecast,
            "ov": body.override_value,
            "reason": body.reason,
            "notes": body.notes or "",
            "uid": current_user.get("sub", ""),
        },
    )
    row = result.fetchone()
    await db.commit()

    background_tasks.add_task(
        _tag_for_priority_retraining, body.store_id, body.item_id, body.override_date
    )

    return OverrideRead(
        id=str(row[0]),
        item_id=body.item_id,
        store_id=body.store_id,
        override_date=body.override_date,
        model_forecast=model_forecast,
        override_value=body.override_value,
        reason=body.reason,
        notes=body.notes,
        created_at=row[1].isoformat(),
    )


@router.get("", response_model=List[OverrideRead])
async def list_overrides(
    store_id: Optional[str] = Query(None),
    item_id: Optional[str] = Query(None),
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
) -> List[OverrideRead]:
    """List forecast overrides, optionally filtered by store or item. Newest first."""
    clauses: list = []
    params: dict = {}
    if store_id:
        clauses.append("store_id = :store_id")
        params["store_id"] = store_id
    if item_id:
        clauses.append("item_id = :item_id")
        params["item_id"] = item_id

    where = ("WHERE " + " AND ".join(clauses)) if clauses else ""

    result = await db.execute(
        text(f"""
            SELECT id, item_id, store_id, override_date,
                   model_forecast, override_value, reason, notes, created_at,
                   actual_value, override_mape, model_mape
            FROM forecast_overrides
            {where}
            ORDER BY created_at DESC
            LIMIT 500
        """),
        params,
    )
    rows = result.fetchall()
    return [
        OverrideRead(
            id=str(r[0]),
            item_id=r[1],
            store_id=r[2],
            override_date=r[3],
            model_forecast=float(r[4]) if r[4] is not None else 0.0,
            override_value=float(r[5]),
            reason=r[6],
            notes=r[7],
            created_at=r[8].isoformat(),
            actual_value=float(r[9]) if r[9] is not None else None,
            override_mape=float(r[10]) if r[10] is not None else None,
            model_mape=float(r[11]) if r[11] is not None else None,
        )
        for r in rows
    ]


@router.get("/retrain-signals", response_model=List[dict])
async def list_retrain_signals(
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(require_planner),
) -> List[dict]:
    """Return pending priority-retrain signals created by PLANNER overrides.

    Called by the Prefect monitoring flow at the start of each cycle to identify
    items that need expedited retraining ahead of the normal schedule.
    """
    result = await db.execute(
        text("""
            SELECT input_context, timestamp
            FROM agent_decisions
            WHERE node = 'OverrideSignal' AND outcome = 'PENDING'
            ORDER BY timestamp DESC
            LIMIT 200
        """),
    )
    rows = result.fetchall()
    return [
        {
            "context": r[0],
            "queued_at": r[1].isoformat() if r[1] else None,
        }
        for r in rows
    ]
