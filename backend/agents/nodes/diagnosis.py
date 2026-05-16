"""DiagnosisNode — classifies root cause via OpenAI gpt-4o-mini.

Calls OpenAI via LangChain ChatOpenAI. Parses JSON response into one of
six root-cause labels. Falls back to a rule-based heuristic if the LLM
call fails so the graph never halts on an unavailable or misconfigured key.
"""

import json
import re
from datetime import datetime, timezone

from langchain_core.messages import HumanMessage
from langchain_openai import ChatOpenAI
from tenacity import retry, stop_after_attempt, wait_fixed

from agents.db import save_decision
from core.websocket import publish_agent_event
from agents.prompts import DIAGNOSIS_PROMPT_TEMPLATE
from agents.state import AgentState
from core.config import settings
from core.database import AsyncSessionLocal
from core.logging import get_logger

logger = get_logger(__name__)

VALID_ROOT_CAUSES = {
    "PROMOTION_EFFECT",
    "SEASONALITY_SHIFT",
    "GRADUAL_DRIFT",
    "EXTERNAL_SHOCK",
    "DATA_QUALITY",
    "NEW_PRODUCT",
}

_llm = ChatOpenAI(
    model="gpt-4o-mini",
    api_key=settings.openai_api_key,
    temperature=0,
    max_tokens=1000,
)


# ── LLM call ──────────────────────────────────────────────────────────────────

@retry(stop=stop_after_attempt(3), wait=wait_fixed(2))
async def _call_llm(prompt: str) -> str:
    response = await _llm.ainvoke([HumanMessage(content=prompt)])
    return response.content


def _parse_json(text: str) -> dict:
    """Extract JSON dict from llama3 output, handling markdown fences."""
    # Direct parse
    try:
        return json.loads(text.strip())
    except (json.JSONDecodeError, ValueError):
        pass

    # ```json ... ``` fence
    match = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", text, re.DOTALL)
    if match:
        try:
            return json.loads(match.group(1))
        except (json.JSONDecodeError, ValueError):
            pass

    # Any {...} block
    match = re.search(r"\{[^{}]*\}", text, re.DOTALL)
    if match:
        try:
            return json.loads(match.group(0))
        except (json.JSONDecodeError, ValueError):
            pass

    return {}


def _rule_based_fallback(state: AgentState) -> dict:
    """Heuristic root-cause classification when LLM is unavailable."""
    drift_type = state.get("drift_type") or ""
    psi = state.get("psi_score") or 0.0
    mape_curr = state.get("mape_current") or 0.0
    mape_base = state.get("mape_baseline") or 0.0

    if drift_type == "DATA_DRIFT" and psi > 0.5:
        return {"root_cause": "DATA_QUALITY", "confidence": 0.7,
                "rationale": "High PSI score suggests data quality issue."}

    if mape_curr - mape_base > 0.15:
        return {"root_cause": "EXTERNAL_SHOCK", "confidence": 0.6,
                "rationale": "Sharp MAPE degradation consistent with external shock."}

    if drift_type == "CONCEPT_DRIFT":
        return {"root_cause": "GRADUAL_DRIFT", "confidence": 0.65,
                "rationale": "Gradual concept drift detected in predictions."}

    return {"root_cause": "SEASONALITY_SHIFT", "confidence": 0.5,
            "rationale": "Default: seasonal pattern shift is the most common cause."}


# ── Node ──────────────────────────────────────────────────────────────────────

async def diagnosis_node(state: AgentState) -> AgentState:
    """Call Ollama llama3 to classify root cause; fall back to heuristic."""
    logger.info({
        "node": "DiagnosisNode",
        "store_id": state["store_id"],
        "item_id": state["item_id"],
    })

    mape_curr = state.get("mape_current") or 0.0
    mape_base = state.get("mape_baseline") or 0.0
    psi = state.get("psi_score") or 0.0
    drift_type = state.get("drift_type") or "unknown"

    root_cause = None
    confidence = 0.0
    rationale = ""
    llm_ok = False

    # ── LLM call ─────────────────────────────────────────────────────────────
    try:
        prompt = DIAGNOSIS_PROMPT_TEMPLATE.format(
            store_id=state["store_id"],
            item_id=state["item_id"],
            mape_current=mape_curr,
            mape_baseline=mape_base,
            drift_type=drift_type,
            psi_score=psi,
        )
        raw = await _call_llm(prompt)
        parsed = _parse_json(raw)

        rc = str(parsed.get("root_cause", "")).upper().strip()
        if rc in VALID_ROOT_CAUSES:
            root_cause = rc
            confidence = float(parsed.get("confidence", 0.7))
            rationale = str(parsed.get("rationale", ""))
            llm_ok = True
            logger.info(
                "DiagnosisNode LLM: root_cause=%s confidence=%.2f",
                root_cause, confidence,
            )
        else:
            logger.warning(
                "LLM returned unknown root_cause %r — falling back to heuristic", rc
            )

    except Exception as exc:
        logger.warning("DiagnosisNode LLM call failed: %s", exc)

    # ── Heuristic fallback ────────────────────────────────────────────────────
    if not llm_ok:
        fb = _rule_based_fallback(state)
        root_cause = fb["root_cause"]
        confidence = fb["confidence"]
        rationale = fb["rationale"] + " (heuristic fallback)"
        logger.info("DiagnosisNode heuristic fallback: root_cause=%s", root_cause)

    # ── Audit log ─────────────────────────────────────────────────────────────
    async with AsyncSessionLocal() as db:
        try:
            await save_decision(
                db=db,
                node="DiagnosisNode",
                input_context={
                    "store_id": state["store_id"],
                    "item_id": state["item_id"],
                    "mape_current": mape_curr,
                    "psi_score": psi,
                    "drift_type": drift_type,
                },
                decision=root_cause or "UNKNOWN",
                rationale=rationale,
                root_cause=root_cause,
                outcome="COMPLETED",
                mape_before=state.get("mape_current"),
                tokens_used=state.get("llm_tokens_used", 0),
            )
            await db.commit()
        except Exception as exc:
            logger.warning("Audit log write failed: %s", exc)

    await publish_agent_event({
        "event_type": "DIAGNOSIS_COMPLETE",
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "severity": "WARNING" if root_cause in {"EXTERNAL_SHOCK", "DATA_QUALITY"} else "INFO",
        "message": f"Root cause: {root_cause} (confidence={confidence:.0%}) for {state['store_id']}/{state['item_id']}",
        "payload": {
            "store_id": state["store_id"],
            "item_id": state["item_id"],
            "root_cause": root_cause,
            "confidence": confidence,
        },
    })

    return {
        **state,
        "root_cause": root_cause,
        "diagnosis_confidence": confidence,
        "diagnosis_rationale": rationale,
    }
