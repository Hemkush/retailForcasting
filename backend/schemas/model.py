"""Pydantic schemas for model registry endpoints."""

from typing import List, Optional

from pydantic import BaseModel


class ModelRegistryEntry(BaseModel):
    id: str
    model_name: str
    version: str
    is_champion: bool
    mape: float
    rmse: float
    interval_coverage: float
    training_mode: str
    promoted_at: Optional[str] = None
    run_id: str

    class Config:
        from_attributes = True


class ModelRegistryResponse(BaseModel):
    models: List[ModelRegistryEntry]


class RollbackRequest(BaseModel):
    reason: str
