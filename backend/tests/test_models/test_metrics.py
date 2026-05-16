"""Unit tests for monitoring.metrics functions."""

import numpy as np
import pytest

from monitoring.metrics import (
    compute_business_cost,
    compute_interval_coverage,
    compute_mape,
    compute_rmse,
)


def test_mape_perfect_forecast() -> None:
    actuals = np.array([10.0, 20.0, 30.0])
    forecasts = np.array([10.0, 20.0, 30.0])
    assert compute_mape(actuals, forecasts) == pytest.approx(0.0)


def test_mape_ignores_zero_actuals() -> None:
    actuals = np.array([0.0, 10.0])
    forecasts = np.array([5.0, 20.0])
    assert compute_mape(actuals, forecasts) == pytest.approx(1.0)


def test_rmse_known_value() -> None:
    actuals = np.array([3.0, 4.0])
    forecasts = np.array([0.0, 0.0])
    assert compute_rmse(actuals, forecasts) == pytest.approx(2.5, rel=1e-4)


def test_business_cost_underforecast_penalised_more() -> None:
    actuals = np.array([10.0])
    under_forecast = np.array([5.0])   # underforecast by 5 → cost = 5 * 2.0 = 10
    over_forecast = np.array([15.0])   # overforecast by 5 → cost = 5 * 0.5 = 2.5
    assert compute_business_cost(actuals, under_forecast) > compute_business_cost(
        actuals, over_forecast
    )


def test_interval_coverage_full() -> None:
    actuals = np.array([5.0, 10.0, 15.0])
    lower = np.array([1.0, 8.0, 12.0])
    upper = np.array([9.0, 12.0, 20.0])
    assert compute_interval_coverage(actuals, lower, upper) == pytest.approx(1.0)
