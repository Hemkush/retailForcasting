"""LangGraph AgentState TypedDict — all fields JSON-serialisable."""

from typing import Optional, TypedDict


class AgentState(TypedDict):
    """Complete state passed between all agent nodes in the LangGraph graph."""

    # Trigger context
    store_id: str
    item_id: str
    trigger: str  # "scheduled" | "manual" | "drift_alert"

    # Monitoring outputs
    mape_current: Optional[float]
    mape_baseline: Optional[float]
    drift_detected: bool
    drift_type: Optional[str]  # DATA_DRIFT | CONCEPT_DRIFT | SEASONALITY_DRIFT
    psi_score: Optional[float]

    # Diagnosis outputs
    root_cause: Optional[str]
    # PROMOTION_EFFECT | SEASONALITY_SHIFT | GRADUAL_DRIFT
    # | EXTERNAL_SHOCK | DATA_QUALITY | NEW_PRODUCT
    diagnosis_confidence: Optional[float]
    diagnosis_rationale: Optional[str]

    # Decision outputs
    recommended_action: Optional[str]
    requires_human_review: bool
    decision_rationale: Optional[str]

    # Training outputs
    new_model_run_id: Optional[str]
    new_model_mape: Optional[float]
    new_model_coverage: Optional[float]
    training_mode: Optional[str]  # full | incremental | shadow

    # Evaluation outputs
    promoted: bool
    evaluation_summary: Optional[str]
    mape_improvement: Optional[float]

    # Cross-cutting
    llm_tokens_used: int
    error: Optional[str]
    circuit_breaker_open: bool

    # Human review queue entry ID (set when decision routes to review)
    human_review_id: Optional[str]
