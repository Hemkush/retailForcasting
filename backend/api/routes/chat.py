"""AI chat — natural language queries over the live Demand-IQ database."""

import json
from datetime import datetime, timedelta, timezone
from typing import Any, AsyncGenerator, Dict, List, Optional

from fastapi import APIRouter, Depends
from fastapi.responses import StreamingResponse
from langchain_core.messages import AIMessage, HumanMessage, SystemMessage, ToolMessage
from langchain_openai import ChatOpenAI
from pydantic import BaseModel
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from api.deps import get_current_user, get_db
from core.config import settings
from core.logging import get_logger

logger = get_logger(__name__)
router = APIRouter(prefix="/api/v1/chat", tags=["chat"])

_SYSTEM_PROMPT = """\
You are Demand-IQ's AI analyst — embedded in an autonomous demand forecasting platform for retail supply chains.

You have live database access via tools. ALWAYS call at least one tool before answering data questions. Never invent numbers.

System context:
- 30,490 product-store series across 10 Walmart stores: CA_1–CA_4, TX_1–TX_3, WI_1–WI_3
- 3 product categories: FOODS, HOBBIES, HOUSEHOLD
- 5-node LangGraph pipeline: MonitoringNode → DiagnosisNode → DecisionNode → TrainingNode → EvaluationNode
- Champion model: LightGBM (global), 25 engineered features, Optuna-tuned
- Key metrics: MAPE < 15% is target; interval coverage 78–82% for 80% bands; drift threshold PSI > 0.2

Response style:
- Be concise and data-driven. Bold key numbers with **value**.
- If the system has not run yet and tables are empty, acknowledge this and explain what the metric means.
- Never fabricate data — if a tool returns no rows, say so clearly and explain why it might be empty.
"""

_TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "get_store_accuracy",
            "description": "Get forecast MAPE accuracy ranked by store. Use when asked about accuracy, performance, worst/best stores, or which stores need attention.",
            "parameters": {
                "type": "object",
                "properties": {
                    "days": {"type": "integer", "description": "Look-back window in days", "default": 30},
                    "store_id": {"type": "string", "description": "Optional: filter to a single store, e.g. CA_1"},
                },
                "required": [],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_drift_summary",
            "description": "Get active drift alerts grouped by severity and type. Use when asked about drift, distribution shifts, anomalies, or data quality.",
            "parameters": {
                "type": "object",
                "properties": {
                    "include_resolved": {"type": "boolean", "description": "Include resolved alerts (default false)", "default": False},
                },
                "required": [],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_recent_decisions",
            "description": "Get the most recent autonomous agent decisions with root cause diagnosis and outcomes. Use when asked what the agent has done, why it acted, or about retraining history.",
            "parameters": {
                "type": "object",
                "properties": {
                    "limit": {"type": "integer", "description": "Number of decisions to return (max 20)", "default": 10},
                    "root_cause": {"type": "string", "description": "Optional filter: PROMOTION_EFFECT | SEASONALITY_SHIFT | GRADUAL_DRIFT | EXTERNAL_SHOCK | DATA_QUALITY | NEW_PRODUCT"},
                },
                "required": [],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_model_status",
            "description": "Get the current champion model metrics and all registered versions. Use when asked about model performance, the champion, or model versions.",
            "parameters": {"type": "object", "properties": {}, "required": []},
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_review_queue_status",
            "description": "Get counts and pending items in the human review queue. Use when asked about approvals, pending decisions, or human-in-the-loop activity.",
            "parameters": {"type": "object", "properties": {}, "required": []},
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_kpi_summary",
            "description": "Get high-level operational KPIs: total decisions, retrains, drift events, overrides, review queue. Use for general health checks or system summaries.",
            "parameters": {
                "type": "object",
                "properties": {
                    "days": {"type": "integer", "description": "Look-back window in days", "default": 30},
                },
                "required": [],
            },
        },
    },
]


# ── Tool implementations ───────────────────────────────────────────────────────

async def _get_store_accuracy(db: AsyncSession, days: int = 30, store_id: Optional[str] = None) -> str:
    days = max(1, min(int(days), 365))
    since = datetime.now(timezone.utc) - timedelta(days=days)
    end_ts = datetime.now(timezone.utc)

    if store_id:
        result = await db.execute(
            text("""
                SELECT
                    input_context->>'store_id'                        AS store,
                    COUNT(*)                                           AS decisions,
                    AVG(COALESCE(mape_after, mape_before))            AS avg_mape,
                    MIN(COALESCE(mape_after, mape_before))            AS best_mape,
                    MAX(COALESCE(mape_after, mape_before))            AS worst_mape
                FROM agent_decisions
                WHERE timestamp BETWEEN :since AND :end
                  AND input_context->>'store_id' = :sid
                  AND input_context->>'store_id' IS NOT NULL
                GROUP BY 1
            """),
            {"since": since, "end": end_ts, "sid": store_id},
        )
    else:
        result = await db.execute(
            text("""
                SELECT
                    input_context->>'store_id'                        AS store,
                    COUNT(*)                                           AS decisions,
                    AVG(COALESCE(mape_after, mape_before))            AS avg_mape,
                    MIN(COALESCE(mape_after, mape_before))            AS best_mape,
                    MAX(COALESCE(mape_after, mape_before))            AS worst_mape
                FROM agent_decisions
                WHERE timestamp BETWEEN :since AND :end
                  AND input_context->>'store_id' IS NOT NULL
                GROUP BY 1
                ORDER BY avg_mape ASC NULLS LAST
            """),
            {"since": since, "end": end_ts},
        )

    rows = result.fetchall()
    if not rows:
        return (
            f"No agent decision data found for the past {days} days"
            + (f" for store {store_id}" if store_id else "")
            + ". The monitoring pipeline may not have run yet."
        )

    lines = [f"Store accuracy — past {days} days ({len(rows)} store(s)):"]
    for r in rows:
        store = r[0] or "unknown"
        mape = float(r[2]) * 100 if r[2] else None
        mape_str = f"**{mape:.1f}%**" if mape else "N/A"
        lines.append(f"  {store}: MAPE {mape_str}  ({int(r[1])} decisions)")
    return "\n".join(lines)


async def _get_drift_summary(db: AsyncSession, include_resolved: bool = False) -> str:
    result = await db.execute(
        text("""
            SELECT severity, drift_type, COUNT(*) AS cnt,
                   ARRAY_AGG(DISTINCT store_id) FILTER (WHERE store_id IS NOT NULL) AS stores
            FROM drift_alerts
            WHERE (:inc_resolved = TRUE OR resolved = FALSE)
            GROUP BY severity, drift_type
            ORDER BY
                CASE severity WHEN 'HIGH' THEN 1 WHEN 'MEDIUM' THEN 2 ELSE 3 END,
                cnt DESC
        """),
        {"inc_resolved": include_resolved},
    )
    rows = result.fetchall()
    if not rows:
        scope = "All" if include_resolved else "Active"
        return f"{scope} drift alerts: none. All monitored series are within normal distribution bounds (PSI < 0.2)."

    total = sum(int(r[2]) for r in rows)
    label = "All" if include_resolved else "Active"
    lines = [f"{label} drift alerts — **{total} total**:"]
    for r in rows:
        severity, drift_type, cnt, stores = r
        store_list = ", ".join((stores or [])[:5])
        if stores and len(stores) > 5:
            store_list += f" +{len(stores) - 5} more"
        lines.append(f"  [{severity}] {drift_type}: **{cnt}** alert(s) — {store_list or 'stores not recorded'}")
    return "\n".join(lines)


async def _get_recent_decisions(db: AsyncSession, limit: int = 10, root_cause: Optional[str] = None) -> str:
    limit = max(1, min(int(limit), 20))
    params: Dict[str, Any] = {"limit": limit}

    where = "WHERE 1=1"
    if root_cause:
        where += " AND root_cause = :root_cause"
        params["root_cause"] = root_cause.upper()

    result = await db.execute(
        text(f"""
            SELECT timestamp, node, decision, root_cause, outcome,
                   mape_before, mape_after, openai_tokens_used
            FROM agent_decisions
            {where}
            ORDER BY timestamp DESC
            LIMIT :limit
        """),
        params,
    )
    rows = result.fetchall()
    if not rows:
        suffix = f" for root cause {root_cause}" if root_cause else ""
        return f"No agent decisions found{suffix}. The autonomous pipeline may not have run yet."

    lines = [f"Last {len(rows)} agent decision(s){f' — root cause: {root_cause}' if root_cause else ''}:"]
    for r in rows:
        ts = r[0].strftime("%Y-%m-%d %H:%M") if r[0] else "?"
        mape_change = ""
        if r[5] is not None and r[6] is not None:
            delta = (float(r[6]) - float(r[5])) * 100
            mape_change = f"  MAPE: {float(r[5])*100:.1f}%→{float(r[6])*100:.1f}% ({delta:+.1f}pp)"
        lines.append(f"  {ts} | **{r[1]}** → {r[2]} | cause: {r[3] or '—'} | {r[4]}{mape_change}")
    return "\n".join(lines)


async def _get_model_status(db: AsyncSession) -> str:
    result = await db.execute(
        text("""
            SELECT model_name, version, is_champion, mape, rmse,
                   interval_coverage, training_mode, promoted_at
            FROM model_registry
            ORDER BY is_champion DESC, created_at DESC
            LIMIT 10
        """)
    )
    rows = result.fetchall()
    if not rows:
        return "No models registered yet. LightGBM global model will appear here after the first training run completes."

    champion = next((r for r in rows if r[2]), None)
    lines = []
    if champion:
        promo = champion[7].strftime("%Y-%m-%d") if champion[7] else "not set"
        lines += [
            f"Champion: **{champion[0]} {champion[1]}**",
            f"  MAPE: **{float(champion[3])*100:.2f}%**  |  RMSE: {float(champion[4]):.3f}  |  Coverage: {float(champion[5])*100:.1f}%",
            f"  Training mode: {champion[6]}  |  Promoted: {promo}",
        ]
    else:
        lines.append("No champion model designated yet.")

    challengers = [r for r in rows if not r[2]]
    if challengers:
        lines.append(f"\n{len(challengers)} challenger(s):")
        for r in challengers:
            lines.append(f"  {r[0]} {r[1]}: MAPE {float(r[3])*100:.2f}%")
    return "\n".join(lines)


async def _get_review_queue_status(db: AsyncSession) -> str:
    result = await db.execute(
        text("""
            SELECT status, alert_type, COUNT(*) AS cnt
            FROM human_review_queue
            GROUP BY status, alert_type
            ORDER BY
                CASE status WHEN 'PENDING' THEN 1 WHEN 'APPROVED' THEN 2 ELSE 3 END,
                cnt DESC
        """)
    )
    rows = result.fetchall()
    if not rows:
        return "Human review queue is empty — no planner action required."

    pending = sum(int(r[2]) for r in rows if r[0] == "PENDING")
    approved = sum(int(r[2]) for r in rows if r[0] == "APPROVED")
    rejected = sum(int(r[2]) for r in rows if r[0] == "REJECTED")
    lines = [f"Review queue: **{pending} pending**, {approved} approved, {rejected} rejected"]
    if pending:
        lines.append("Pending by type:")
        for r in rows:
            if r[0] == "PENDING":
                lines.append(f"  {r[1]}: {r[2]} item(s)")
    return "\n".join(lines)


async def _get_kpi_summary(db: AsyncSession, days: int = 30) -> str:
    days = max(1, min(int(days), 365))
    since = datetime.now(timezone.utc) - timedelta(days=days)
    end_ts = datetime.now(timezone.utc)
    params = {"since": since, "end": end_ts}

    ad = (await db.execute(
        text("""
            SELECT COUNT(*),
                   SUM(CASE WHEN node = 'TrainingNode' THEN 1 END),
                   SUM(CASE WHEN decision = 'HUMAN_REVIEW_REQUIRED' THEN 1 END),
                   AVG(COALESCE(mape_after, mape_before))
            FROM agent_decisions WHERE timestamp BETWEEN :since AND :end
        """), params,
    )).fetchone()

    drift = (await db.execute(
        text("SELECT COUNT(*) FROM drift_alerts WHERE created_at BETWEEN :since AND :end"), params,
    )).scalar() or 0

    overrides = (await db.execute(
        text("SELECT COUNT(*) FROM forecast_overrides WHERE created_at BETWEEN :since AND :end"), params,
    )).scalar() or 0

    total_decisions = int(ad[0] or 0)
    if total_decisions == 0 and int(drift) == 0:
        return (
            f"No activity in the past {days} days — the autonomous pipeline has not run yet, "
            "or data predates the tracking window."
        )

    avg_mape = f"**{float(ad[3])*100:.1f}%**" if ad[3] else "N/A"
    return (
        f"Demand-IQ KPIs — past {days} days:\n"
        f"  Agent decisions: **{total_decisions}**\n"
        f"  Model retrains: **{int(ad[1] or 0)}**\n"
        f"  Human reviews triggered: **{int(ad[2] or 0)}**\n"
        f"  Drift alerts: **{int(drift)}**\n"
        f"  Planner overrides: **{int(overrides)}**\n"
        f"  Avg MAPE: {avg_mape}"
    )


async def _dispatch(name: str, args: Dict[str, Any], db: AsyncSession) -> str:
    try:
        if name == "get_store_accuracy":
            return await _get_store_accuracy(db, **args)
        if name == "get_drift_summary":
            return await _get_drift_summary(db, **args)
        if name == "get_recent_decisions":
            return await _get_recent_decisions(db, **args)
        if name == "get_model_status":
            return await _get_model_status(db)
        if name == "get_review_queue_status":
            return await _get_review_queue_status(db)
        if name == "get_kpi_summary":
            return await _get_kpi_summary(db, **args)
        return f"Unknown tool: {name}"
    except Exception as exc:
        logger.exception("Chat tool %s failed", name)
        return f"Tool {name} encountered an error: {exc}"


# ── Request schema ─────────────────────────────────────────────────────────────

class ChatRequest(BaseModel):
    message: str
    history: List[Dict[str, str]] = []


# ── Endpoint ───────────────────────────────────────────────────────────────────

@router.post("")
async def chat(
    body: ChatRequest,
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_user),
) -> StreamingResponse:
    """Stream an AI response to a natural language question about the Demand-IQ system.

    Events emitted (newline-delimited JSON wrapped in SSE `data:` lines):
      {"type": "tool_start", "name": "<tool>", "args": {...}}
      {"type": "tool_end",   "name": "<tool>", "result": "<summary>"}
      {"type": "token",      "content": "<text chunk>"}
      {"type": "done"}
      {"type": "error",      "message": "<text>"}
    """

    async def generate() -> AsyncGenerator[str, None]:
        try:
            llm_tools = ChatOpenAI(
                model="gpt-4o-mini",
                api_key=settings.openai_api_key,
                base_url="https://us.api.openai.com/v1",
                temperature=0,
                streaming=False,
            ).bind_tools(_TOOLS)

            llm_stream = ChatOpenAI(
                model="gpt-4o-mini",
                api_key=settings.openai_api_key,
                base_url="https://us.api.openai.com/v1",
                temperature=0,
                streaming=True,
            )

            # Build message history (cap at 10 prior turns)
            lc_messages: List = [SystemMessage(_SYSTEM_PROMPT)]
            for h in body.history[-20:]:
                role = h.get("role", "")
                content = h.get("content", "")
                if role == "user":
                    lc_messages.append(HumanMessage(content))
                elif role == "assistant":
                    lc_messages.append(AIMessage(content))
            lc_messages.append(HumanMessage(body.message))

            # Agent loop — max 3 tool rounds
            for _ in range(3):
                response: AIMessage = await llm_tools.ainvoke(lc_messages)

                if not response.tool_calls:
                    break

                lc_messages.append(response)

                for tc in response.tool_calls:
                    tool_name = tc["name"]
                    tool_args = tc.get("args") or {}

                    yield f"data: {json.dumps({'type': 'tool_start', 'name': tool_name, 'args': tool_args})}\n\n"

                    result = await _dispatch(tool_name, tool_args, db)

                    yield f"data: {json.dumps({'type': 'tool_end', 'name': tool_name, 'result': result[:600]})}\n\n"

                    lc_messages.append(ToolMessage(content=result, tool_call_id=tc["id"]))

            # Stream the final text answer
            async for chunk in llm_stream.astream(lc_messages):
                if chunk.content:
                    yield f"data: {json.dumps({'type': 'token', 'content': chunk.content})}\n\n"

            yield f"data: {json.dumps({'type': 'done'})}\n\n"

        except Exception as exc:
            logger.exception("Chat stream failed")
            yield f"data: {json.dumps({'type': 'error', 'message': str(exc)})}\n\n"

    return StreamingResponse(
        generate(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )
