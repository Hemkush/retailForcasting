"""MAPE, RMSE, and business cost metric computations using numpy."""

import numpy as np


def compute_mape(actuals: np.ndarray, forecasts: np.ndarray) -> float:
    """Return Mean Absolute Percentage Error, ignoring zero actuals.

    Args:
        actuals: array of actual sales values.
        forecasts: array of forecast values (same length).
    """
    mask = actuals != 0
    if not mask.any():
        return 0.0
    return float(np.mean(np.abs((actuals[mask] - forecasts[mask]) / actuals[mask])))


def compute_rmse(actuals: np.ndarray, forecasts: np.ndarray) -> float:
    """Return Root Mean Square Error."""
    return float(np.sqrt(np.mean((actuals - forecasts) ** 2)))


def compute_business_cost(actuals: np.ndarray, forecasts: np.ndarray) -> float:
    """Return total business cost: underforecast * 2.0 + overforecast * 0.5.

    Underforecast = stockout risk (higher penalty).
    Overforecast = holding cost (lower penalty).
    """
    errors = actuals - forecasts
    underforecast = np.maximum(errors, 0)   # actual > forecast → stockout
    overforecast = np.maximum(-errors, 0)   # forecast > actual → overstock
    return float(np.sum(underforecast * 2.0 + overforecast * 0.5))


def compute_interval_coverage(
    actuals: np.ndarray,
    lower_80: np.ndarray,
    upper_80: np.ndarray,
) -> float:
    """Return fraction of actuals within the 80% prediction interval."""
    covered = (actuals >= lower_80) & (actuals <= upper_80)
    return float(covered.mean())
