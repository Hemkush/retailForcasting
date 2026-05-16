"""Pydantic schemas for forecast endpoints."""

from datetime import date
from typing import List, Optional

from pydantic import BaseModel


class ForecastPoint(BaseModel):
    date: date
    forecast: float
    lower_80: float
    upper_80: float
    model: str
    is_override: bool = False


class ForecastResponse(BaseModel):
    item_id: str
    store_id: str
    forecasts: List[ForecastPoint]


class AccuracyMetric(BaseModel):
    store_id: Optional[str] = None
    item_id: Optional[str] = None
    mape: float
    rmse: Optional[float] = None         # computed during training; null if not stored
    bias: float                           # mape_after - mape_before (negative = improvement)
    interval_coverage: Optional[float] = None
    n_samples: int = 0


class AccuracyResponse(BaseModel):
    metrics: List[AccuracyMetric]
    computed_at: str


class OverrideCreate(BaseModel):
    item_id: str
    store_id: str
    override_date: date
    override_value: float
    reason: str  # PROMO_NOT_IN_DATA | LOCAL_KNOWLEDGE | SUPPLY_CONSTRAINT | OTHER
    notes: Optional[str] = None


class OverrideRead(BaseModel):
    id: str
    item_id: str
    store_id: str
    override_date: date
    model_forecast: float
    override_value: float
    reason: str
    notes: Optional[str] = None
    created_at: str
    actual_value: Optional[float] = None      # filled retroactively once the date passes
    override_mape: Optional[float] = None     # |actual - override| / actual
    model_mape: Optional[float] = None        # |actual - model_forecast| / actual
