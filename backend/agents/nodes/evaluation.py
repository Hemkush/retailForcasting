"""EvaluationNode — compare challenger vs champion and promote if criteria pass.

Promotion criteria (from CLAUDE.md §7):
  1. Challenger MAPE must beat champion MAPE by >= 2% relative improvement.
  2. Prediction interval coverage must be >= 78%.
  3. (Business cost check delegated to ModelRegistry.compare_and_promote.)

Circuit breaker side-effects:
  - Successful promotion → record_success() resets consecutive_failures to 0.
  - Failed promotion     → record_failure() increments counter; opens breaker
                           if FAILURE_THRESHOLD (3) is reached.

The evaluation_summary field carries a human-readable result that is stored
in the audit log and surfaced via the API.
"""

from agents.db import save_decision
from agents.safety import circuit_breaker
from agents.state import AgentState
from core.database import AsyncSessionLocal
from core.logging import get_logger

logger = get_logger(__name__)

MAPE_IMPROVEMENT_THRESHOLD = 0.02   # relative; challenger must beat champion by >= 2%
MIN_INTERVAL_COVERAGE = 0.78        # 80% PI must cover >= 78% of actuals


async def evaluation_node(state: AgentState) -> AgentState:
    """Promote challenger if it beats the champion on MAPE and coverage."""
    run_id = state.get("new_model_run_id")
    challenger_mape = state.get("new_model_mape")
    challenger_coverage = state.get("new_model_coverage") or 0.0

    logger.info({
        "node": "EvaluationNode",
        "run_id": run_id,
        "challenger_mape": challenger_mape,
        "challenger_coverage": challenger_coverage,
    })

    promoted = False
    mape_improvement: float | None = None
    evaluation_summary = ""

    # ── Coverage gate (non-negotiable) ────────────────────────────────────────
    if challenger_coverage < MIN_INTERVAL_COVERAGE:
        evaluation_summary = (
            f"Promotion rejected: coverage {challenger_coverage:.3f} "
            f"< {MIN_INTERVAL_COVERAGE:.2f} threshold. "
            f"Challenger run_id={run_id}."
        )
        logger.info("Evaluation: %s", evaluation_summary)
        await _record_failure_and_log(state, run_id, evaluation_summary, promoted=False)
        return {
            **state,
            "promoted": False,
            "mape_improvement": None,
            "evaluation_summary": evaluation_summary,
        }

    # ── Missing challenger metrics ────────────────────────────────────────────
    if run_id is None or challenger_mape is None:
        evaluation_summary = "Promotion skipped: no challenger run_id or MAPE."
        logger.warning("Evaluation: %s", evaluation_summary)
        await _record_failure_and_log(state, run_id, evaluation_summary, promoted=False)
        return {
            **state,
            "promoted": False,
            "mape_improvement": None,
            "evaluation_summary": evaluation_summary,
        }

    # ── Compare with champion via ModelRegistry ───────────────────────────────
    try:
        from models.registry import ModelRegistry

        registry = ModelRegistry()
        champion = registry.get_champion("lightgbm_global")

        if champion is None or champion.get("mape") is None:
            # No existing champion → promote unconditionally (first model)
            promoted = registry.compare_and_promote(
                model_name="lightgbm_global",
                run_id=run_id,
                challenger_mape=challenger_mape,
                challenger_coverage=challenger_coverage,
            )
            mape_improvement = None
            evaluation_summary = (
                f"No existing champion — challenger promoted directly. "
                f"MAPE={challenger_mape:.4f} coverage={challenger_coverage:.3f}."
            )
        else:
            champion_mape = champion["mape"]
            relative_imp = (champion_mape - challenger_mape) / max(champion_mape, 1e-9)
            mape_improvement = relative_imp

            promoted = registry.compare_and_promote(
                model_name="lightgbm_global",
                run_id=run_id,
                challenger_mape=challenger_mape,
                challenger_coverage=challenger_coverage,
                champion_mape=champion_mape,
            )

            if promoted:
                evaluation_summary = (
                    f"Challenger promoted: MAPE {champion_mape:.4f} -> {challenger_mape:.4f} "
                    f"(+{relative_imp*100:.1f}% improvement) "
                    f"coverage={challenger_coverage:.3f}. run_id={run_id}."
                )
            else:
                evaluation_summary = (
                    f"Promotion rejected: MAPE improvement {relative_imp*100:.1f}% "
                    f"< {MAPE_IMPROVEMENT_THRESHOLD*100:.0f}% threshold "
                    f"(champion={champion_mape:.4f} challenger={challenger_mape:.4f}). "
                    f"run_id={run_id}."
                )

        logger.info("Evaluation result: promoted=%s — %s", promoted, evaluation_summary)

    except Exception as exc:
        evaluation_summary = f"Evaluation failed: {exc}"
        logger.error("EvaluationNode error: %s", exc)
        promoted = False

    # ── Circuit breaker update + audit log ────────────────────────────────────
    await _record_failure_and_log(
        state, run_id, evaluation_summary, promoted=promoted,
        mape_improvement=mape_improvement, challenger_mape=challenger_mape,
    )

    return {
        **state,
        "promoted": promoted,
        "mape_improvement": mape_improvement,
        "evaluation_summary": evaluation_summary,
    }


# ── Helper ────────────────────────────────────────────────────────────────────

async def _record_failure_and_log(
    state: AgentState,
    run_id: str | None,
    summary: str,
    promoted: bool,
    mape_improvement: float | None = None,
    challenger_mape: float | None = None,
) -> None:
    """Update circuit breaker and write audit log row."""
    async with AsyncSessionLocal() as db:
        try:
            # Circuit breaker
            if promoted:
                await circuit_breaker.record_success(db)
            else:
                reason = summary[:200]  # truncate for DB column
                await circuit_breaker.record_failure(db, reason)

            # Audit log
            await save_decision(
                db=db,
                node="EvaluationNode",
                input_context={
                    "store_id": state["store_id"],
                    "item_id": state["item_id"],
                    "run_id": run_id,
                    "challenger_mape": challenger_mape,
                    "mape_improvement": mape_improvement,
                },
                decision="PROMOTED" if promoted else "REJECTED",
                rationale=summary,
                root_cause=state.get("root_cause"),
                outcome="COMPLETED",
                mape_before=state.get("mape_current"),
                mape_after=challenger_mape,
                run_id=run_id,
            )
            await db.commit()
        except Exception as exc:
            logger.warning("EvaluationNode DB write failed: %s", exc)
