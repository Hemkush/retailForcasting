"""Fairness and bias monitoring for demand forecasting models.

Computes per-store and per-category MAPE disparity to detect whether the
model systematically underperforms for certain groups of stores or product
categories — a core responsible AI requirement.

Fairness score = max_group_mape / mean_group_mape
  - 1.0  = perfect equality (every group has the same error)
  - >1.5 = concerning disparity (worst group is 50% worse than average)
  - >2.0 = severe bias (worth flagging as a critical alert)
"""

import logging
from typing import Dict, List, Optional, Tuple

logger = logging.getLogger(__name__)

# Alert threshold: if a store's MAPE exceeds mean + OUTLIER_SIGMA * std, flag it
OUTLIER_SIGMA = 1.5

# Fairness score at which we raise a WARNING alert
FAIRNESS_WARN_THRESHOLD = 1.5

# Fairness score at which we raise a CRITICAL alert
FAIRNESS_CRITICAL_THRESHOLD = 2.0


def compute_store_fairness(mape_by_store: Dict[str, float]) -> Dict:
    """Compute fairness metrics across stores.

    Args:
        mape_by_store: {store_id -> mean_mape} for the evaluation window.

    Returns:
        Dict with mean, max, min, std, fairness_score, outlier threshold and
        list of outlier store IDs.
    """
    if not mape_by_store:
        return {
            "mape_by_store": {},
            "mean_mape": None,
            "max_mape": None,
            "min_mape": None,
            "std_mape": None,
            "fairness_score": None,
            "outlier_threshold": None,
            "outlier_stores": [],
            "alert_level": None,
        }

    values = list(mape_by_store.values())
    n = len(values)
    mean_mape = sum(values) / n
    max_mape = max(values)
    min_mape = min(values)

    if n > 1:
        variance = sum((v - mean_mape) ** 2 for v in values) / n
        std_mape = variance ** 0.5
    else:
        std_mape = 0.0

    # Fairness score: ratio of worst store to the average
    fairness_score = (max_mape / mean_mape) if mean_mape > 0 else 1.0

    # Outlier: stores whose MAPE exceeds mean + 1.5σ
    outlier_threshold = mean_mape + OUTLIER_SIGMA * std_mape
    outlier_stores = [
        store for store, mape in sorted(mape_by_store.items())
        if mape > outlier_threshold
    ]

    if fairness_score >= FAIRNESS_CRITICAL_THRESHOLD:
        alert_level = "CRITICAL"
    elif fairness_score >= FAIRNESS_WARN_THRESHOLD:
        alert_level = "WARNING"
    else:
        alert_level = "OK"

    logger.info(
        "Store fairness: n=%d mean=%.4f max=%.4f score=%.3f alert=%s outliers=%s",
        n, mean_mape, max_mape, fairness_score, alert_level, outlier_stores,
    )

    return {
        "mape_by_store": mape_by_store,
        "mean_mape": round(mean_mape, 5),
        "max_mape": round(max_mape, 5),
        "min_mape": round(min_mape, 5),
        "std_mape": round(std_mape, 5),
        "fairness_score": round(fairness_score, 4),
        "outlier_threshold": round(outlier_threshold, 5),
        "outlier_stores": outlier_stores,
        "alert_level": alert_level,
    }


def compute_category_fairness(mape_by_category: Dict[str, float]) -> Dict:
    """Compute fairness metrics across product categories (FOODS, HOBBIES, HOUSEHOLD).

    Args:
        mape_by_category: {category -> mean_mape} for the evaluation window.

    Returns:
        Dict with per-category MAPEs, disparity percentage, best/worst category.
    """
    if not mape_by_category:
        return {
            "mape_by_category": {},
            "mean_mape": None,
            "max_category": None,
            "min_category": None,
            "fairness_score": None,
            "max_disparity_pct": None,
            "alert_level": None,
        }

    best_cat = min(mape_by_category, key=mape_by_category.get)  # type: ignore[arg-type]
    worst_cat = max(mape_by_category, key=mape_by_category.get)  # type: ignore[arg-type]
    best_val = mape_by_category[best_cat]
    worst_val = mape_by_category[worst_cat]

    values = list(mape_by_category.values())
    mean_mape = sum(values) / len(values)

    fairness_score = (worst_val / mean_mape) if mean_mape > 0 else 1.0
    max_disparity_pct = ((worst_val - best_val) / best_val * 100) if best_val > 0 else 0.0

    if fairness_score >= FAIRNESS_CRITICAL_THRESHOLD:
        alert_level = "CRITICAL"
    elif fairness_score >= FAIRNESS_WARN_THRESHOLD:
        alert_level = "WARNING"
    else:
        alert_level = "OK"

    return {
        "mape_by_category": mape_by_category,
        "mean_mape": round(mean_mape, 5),
        "max_category": worst_cat,
        "min_category": best_cat,
        "fairness_score": round(fairness_score, 4),
        "max_disparity_pct": round(max_disparity_pct, 2),
        "alert_level": alert_level,
    }


def compute_temporal_fairness(
    weekly_rows: List[Tuple[str, float, float]],
) -> List[Dict]:
    """Compute per-week fairness score from (week_str, mean_mape, max_mape) rows.

    Args:
        weekly_rows: list of (week_iso_str, mean_mape, max_mape) tuples ordered
                     by week ascending.

    Returns:
        List of {week, mean_mape, max_mape, fairness_score} dicts.
    """
    result = []
    for week_str, mean_mape, max_mape in weekly_rows:
        score = (max_mape / mean_mape) if mean_mape and mean_mape > 0 else None
        result.append({
            "week": week_str,
            "mean_mape": round(float(mean_mape), 5) if mean_mape else None,
            "max_mape": round(float(max_mape), 5) if max_mape else None,
            "fairness_score": round(score, 4) if score else None,
        })
    return result


def overall_fairness_rating(store_score: Optional[float], category_score: Optional[float]) -> str:
    """Return a single human-readable fairness rating for the current period.

    Args:
        store_score: store-level fairness score (max/mean MAPE ratio).
        category_score: category-level fairness score.

    Returns:
        "EXCELLENT" | "GOOD" | "FAIR" | "POOR"
    """
    scores = [s for s in [store_score, category_score] if s is not None]
    if not scores:
        return "UNKNOWN"
    worst = max(scores)
    if worst < 1.2:
        return "EXCELLENT"
    if worst < 1.5:
        return "GOOD"
    if worst < 2.0:
        return "FAIR"
    return "POOR"
