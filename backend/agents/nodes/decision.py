"""DecisionNode — maps root cause to an action, routes to human review if needed.

The action mapping is deterministic (rule-based) to ensure consistency.
Ollama llama3 is called only for the rationale explanation that gets stored
in the audit log and shown in the review queue.

Routing rules (from CLAUDE.md):
  EXTERNAL_SHOCK   → FLAG_HUMAN_REVIEW
  DATA_QUALITY     → HALT_ALERT_DATA_QUALITY  (also human review)
  circuit breaker  → FLAG_HUMAN_REVIEW (always)
  PROMOTION_EFFECT → RETRAIN_FULL
  SEASONALITY_SHIFT → RETRAIN_INCREMENTAL
  GRADUAL_DRIFT    → RETRAIN_INCREMENTAL
  NEW_PRODUCT      → RETRAIN_FULL
"""

import json
import re
from datetime import datetime, timezone

from langchain_core.messages import HumanMessage
from langchain_openai import ChatOpenAI
from tenacity import retry, stop_after_attempt, wait_fixed

from agents.db import save_decision, save_review_queue
from core.websocket import publish_agent_event
from agents.prompts import DECISION_PROMPT_TEMPLATE
from agents.state import AgentState
from core.config import settings
from core.database import AsyncSessionLocal
from core.logging import get_logger

logger = get_logger(__name__)

# Deterministic action map — LLM is NOT used for the action selection itself
ACTION_MAP: dict = {
    "PROMOTION_EFFECT":  "RETRAIN_FULL",
    "SEASONALITY_SHIFT": "RETRAIN_INCREMENTAL",
    "GRADUAL_DRIFT":     "RETRAIN_INCREMENTAL",
    "EXTERNAL_SHOCK":    "FLAG_HUMAN_REVIEW",
    "DATA_QUALITY":      "HALT_ALERT_DATA_QUALITY",
    "NEW_PRODUCT":       "RETRAIN_FULL",
}

# Root causes that ALWAYS require human sign-off before any model change
HUMAN_REVIEW_CAUSES = {"EXTERNAL_SHOCK", "DATA_QUALITY"}

_llm = ChatOpenAI(
    model="gpt-4o-mini",
    api_key=settings.openai_api_key,
    temperature=0,
    max_tokens=1000,
)


# ── LLM rationale call ────────────────────────────────────────────────────────

@retry(stop=stop_after_attempt(2), wait=wait_fixed(1))
async def _get_rationale(prompt: str) -> str:
    response = await _llm.ainvoke([HumanMessage(content=prompt)])
    return response.content


# ── Node ──────────────────────────────────────────────────────────────────────

async def decision_node(state: AgentState) -> AgentState:
    """Select action deterministically; use LLM for rationale text."""
    root_cause = (state.get("root_cause") or "UNKNOWN").upper()
    cb_open = state.get("circuit_breaker_open", False)

    logger.info({
        "node": "DecisionNode",
        "root_cause": root_cause,
        "circuit_breaker_open": cb_open,
    })

    # ── Action selection (rule-based) ─────────────────────────────────────────
    if cb_open:
        action = "FLAG_HUMAN_REVIEW"
        requires_human = True
        rule_rationale = (
            "Circuit breaker is open — routing all decisions to human review "
            "until a PLANNER resets it."
        )
    else:
        action = ACTION_MAP.get(root_cause, "FLAG_HUMAN_REVIEW")
        requires_human = root_cause in HUMAN_REVIEW_CAUSES
        rule_rationale = (
            f"Root cause {root_cause} mapped to {action} by policy rules."
        )

    logger.info("DecisionNode: action=%s requires_human=%s", action, requires_human)

    # ── LLM rationale (best-effort, non-blocking) ─────────────────────────────
    rationale = rule_rationale
    try:
        prompt = DECISION_PROMPT_TEMPLATE.format(
            store_id=state["store_id"],
            item_id=state["item_id"],
            root_cause=root_cause,
            diagnosis_confidence=state.get("diagnosis_confidence") or 0.0,
            circuit_breaker_open=cb_open,
        )
        raw = await _get_rationale(prompt)
        # Extract rationale field from JSON; fall back to rule_rationale
        parsed = _extract_rationale(raw)
        if parsed:
            rationale = parsed
    except Exception as exc:
        logger.debug("LLM rationale call failed (%s) — using rule-based text", exc)

    # ── Write audit + human review queue ─────────────────────────────────────
    decision_id = ""
    human_review_id = state.get("human_review_id")

    async with AsyncSessionLocal() as db:
        try:
            decision_id = await save_decision(
                db=db,
                node="DecisionNode",
                input_context={
                    "store_id": state["store_id"],
                    "item_id": state["item_id"],
                    "root_cause": root_cause,
                    "circuit_breaker_open": cb_open,
                },
                decision=action,
                rationale=rationale,
                root_cause=root_cause,
                outcome="PENDING" if requires_human else "COMPLETED",
                mape_before=state.get("mape_current"),
                tokens_used=state.get("llm_tokens_used", 0),
            )
            await db.commit()
        except Exception as exc:
            logger.warning("DecisionNode audit write failed: %s", exc)

    if requires_human and decision_id:
        async with AsyncSessionLocal() as db:
            try:
                human_review_id = await save_review_queue(
                    db=db,
                    alert_type=root_cause,
                    recommendation=rationale,
                    context={
                        "store_id": state["store_id"],
                        "item_id": state["item_id"],
                        "root_cause": root_cause,
                        "recommended_action": action,
                        "mape_current": state.get("mape_current"),
                        "mape_baseline": state.get("mape_baseline"),
                        "psi_score": state.get("psi_score"),
                    },
                    decision_id=decision_id,
                )
                await db.commit()
                logger.info(
                    "Human review item created: id=%s alert_type=%s",
                    human_review_id, root_cause,
                )
            except Exception as exc:
                logger.warning("DecisionNode review queue write failed: %s", exc)

    await publish_agent_event({
        "event_type": "HUMAN_REVIEW_REQUIRED" if requires_human else "DECISION_MADE",
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "severity": "WARNING" if requires_human else "INFO",
        "message": (
            f"Human review required: {action} for {state['store_id']}/{state['item_id']}"
            if requires_human
            else f"Autonomous action: {action} for {state['store_id']}/{state['item_id']}"
        ),
        "payload": {
            "store_id": state["store_id"],
            "item_id": state["item_id"],
            "action": action,
            "root_cause": root_cause,
            "requires_human": requires_human,
        },
    })

    return {
        **state,
        "recommended_action": action,
        "requires_human_review": requires_human,
        "decision_rationale": rationale,
        "human_review_id": human_review_id,
    }


def _extract_rationale(text: str) -> str:
    """Pull 'rationale' string out of LLM JSON response."""
    # Try JSON parse
    try:
        obj = json.loads(text.strip())
        return str(obj.get("rationale", ""))
    except (json.JSONDecodeError, ValueError):
        pass

    # JSON inside markdown fence
    match = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", text, re.DOTALL)
    if match:
        try:
            obj = json.loads(match.group(1))
            return str(obj.get("rationale", ""))
        except (json.JSONDecodeError, ValueError):
            pass

    # Bare JSON object anywhere in text
    match = re.search(r"\{[^{}]*\}", text, re.DOTALL)
    if match:
        try:
            obj = json.loads(match.group(0))
            return str(obj.get("rationale", ""))
        except (json.JSONDecodeError, ValueError):
            pass

    return ""
