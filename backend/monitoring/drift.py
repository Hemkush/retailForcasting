"""Evidently-based drift detection with manual PSI fallback.

PSI (Population Stability Index) threshold: 0.2
  < 0.10  — no significant change
  0.10-0.20 — minor shift, monitor
  > 0.20  — significant shift, trigger diagnosis

If Evidently is installed, a full HTML drift report is also saved to
experiments/simulations/ for analyst review.
"""

import logging
from datetime import datetime
from pathlib import Path
from typing import Any, Dict

import numpy as np

logger = logging.getLogger(__name__)

PSI_THRESHOLD = 0.20


def _compute_psi(
    reference: np.ndarray,
    current: np.ndarray,
    bins: int = 10,
) -> float:
    """Population Stability Index between two 1-D arrays.

    Uses percentile-based bin edges so bins are always populated in the
    reference distribution (avoids log(0) issues).
    """
    eps = 1e-9
    combined = np.concatenate([reference, current])
    edges = np.percentile(combined, np.linspace(0, 100, bins + 1))
    edges = np.unique(edges)
    if len(edges) < 2:
        return 0.0

    ref_counts, _ = np.histogram(reference, bins=edges)
    cur_counts, _ = np.histogram(current, bins=edges)

    ref_pct = np.where(ref_counts == 0, eps, ref_counts / max(len(reference), 1))
    cur_pct = np.where(cur_counts == 0, eps, cur_counts / max(len(current), 1))

    psi = float(np.sum((cur_pct - ref_pct) * np.log(cur_pct / ref_pct)))
    return max(psi, 0.0)


def run_drift_check(
    reference_df: Any,
    current_df: Any,
    store_id: str,
    item_id: str,
) -> Dict:
    """Run PSI drift check on sales; optionally generate Evidently HTML report.

    Args:
        reference_df: pandas DataFrame covering the prior 28-day baseline window.
        current_df:   pandas DataFrame covering the most recent 7-day window.
        store_id:     M5 store identifier (used for report filename).
        item_id:      M5 item identifier (used for report filename).

    Returns:
        {
            "drift_detected": bool,
            "drift_type":     str | None,
            "psi_score":      float,
            "report_path":    str,
        }
    """
    import pandas as pd  # imported here to keep module import time low

    empty_result: Dict = {
        "drift_detected": False,
        "drift_type": None,
        "psi_score": 0.0,
        "report_path": "",
    }

    if (
        reference_df is None
        or current_df is None
        or not isinstance(reference_df, pd.DataFrame)
        or not isinstance(current_df, pd.DataFrame)
        or reference_df.empty
        or current_df.empty
    ):
        logger.debug("Drift check skipped: empty reference or current window")
        return empty_result

    # --- PSI on sales column ------------------------------------------------
    if "sales" not in reference_df.columns or "sales" not in current_df.columns:
        logger.warning("Drift check: 'sales' column missing from dataframes")
        return empty_result

    ref_sales = reference_df["sales"].dropna().values.astype(float)
    cur_sales = current_df["sales"].dropna().values.astype(float)

    if len(ref_sales) < 5 or len(cur_sales) < 3:
        logger.debug("Drift check skipped: insufficient rows (ref=%d cur=%d)",
                     len(ref_sales), len(cur_sales))
        return empty_result

    psi = _compute_psi(ref_sales, cur_sales)
    drift_detected = psi > PSI_THRESHOLD
    drift_type = "DATA_DRIFT" if drift_detected else None

    logger.info(
        "PSI drift check: store=%s item=%s psi=%.4f detected=%s",
        store_id, item_id, psi, drift_detected,
    )

    # --- Evidently HTML report (best-effort) ---------------------------------
    report_path = ""
    try:
        from evidently.report import Report
        from evidently.metric_preset import DataDriftPreset

        numeric_cols = [c for c in reference_df.select_dtypes("number").columns
                        if c in current_df.columns]
        if numeric_cols:
            ref_sub = reference_df[numeric_cols].reset_index(drop=True)
            cur_sub = current_df[numeric_cols].reset_index(drop=True)

            report = Report(metrics=[DataDriftPreset()])
            report.run(reference_data=ref_sub, current_data=cur_sub)

            out_dir = Path("experiments/simulations")
            out_dir.mkdir(parents=True, exist_ok=True)
            ts = datetime.utcnow().strftime("%Y%m%dT%H%M%S")
            report_path = str(out_dir / f"{store_id}_{item_id}_{ts}.html")
            report.save_html(report_path)
            logger.info("Evidently report saved -> %s", report_path)

    except ImportError:
        logger.debug("evidently not installed — PSI-only drift check used")
    except Exception as exc:
        logger.warning("Evidently report failed (PSI result still valid): %s", exc)

    return {
        "drift_detected": drift_detected,
        "drift_type": drift_type,
        "psi_score": psi,
        "report_path": report_path,
    }
