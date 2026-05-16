"""Pydantic schemas for agent decision and review queue endpoints."""

from typing import Any, Dict, List, Optional

from pydantic import BaseModel


class AgentDecisionRead(BaseModel):
    id: str
    timestamp: str
    node: str
    decision: str
    rationale: Optional[str] = None
    root_cause: Optional[str] = None
    outcome: str
    mape_before: Optional[float] = None
    mape_after: Optional[float] = None
    openai_tokens_used: Optional[int] = None
    run_id: Optional[str] = None

    class Config:
        from_attributes = True


class PaginatedDecisions(BaseModel):
    items: List[AgentDecisionRead]
    total: int
    page: int
    page_size: int


class ReviewQueueItem(BaseModel):
    id: str
    created_at: str
    alert_type: str
    agent_recommendation: str
    context: Dict[str, Any]
    status: str

    class Config:
        from_attributes = True


class ReviewQueueAction(BaseModel):
    notes: Optional[str] = None


class AgentEvent(BaseModel):
    event_type: str
    timestamp: str
    severity: str
    message: str
    payload: Dict[str, Any] = {}


class CircuitBreakerState(BaseModel):
    consecutive_failures: int
    is_open: bool
