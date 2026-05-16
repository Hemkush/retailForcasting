"""Walk-forward cross-validation backtesting - 4 folds, 28 days each.

Interface contract for models passed to WalkForwardBacktester.run():
  model.fit(train_df: pd.DataFrame) -> None
  model.predict(feature_df: pd.DataFrame) -> List[Dict]

where each output dict contains: item_id, store_id, date, forecast,
lower_80, upper_80, model_name, model_version.

Each fold trains on all data before the test window; test windows are
non-overlapping 28-day slices taken from the tail of the dataset.

  fold 0 test: [max_date - 4*28, max_date - 3*28)
  fold 1 test: [max_date - 3*28, max_date - 2*28)
  fold 2 test: [max_date - 2*28, max_date - 1*28)
  fold 3 test: [max_date - 1*28, max_date]
"""

import json
import logging
from copy import deepcopy
from datetime import timedelta
from pathlib import Path
from typing import Any, Dict, List

import numpy as np
import pandas as pd

logger = logging.getLogger(__name__)

FOLDS = 4
FOLD_HORIZON = 28  # days per fold
BUSINESS_COST_UNDER = 2.0   # cost per underforecast unit
BUSINESS_COST_OVER = 0.5    # cost per overforecast unit


class WalkForwardBacktester:
    """Walk-forward cross-validation with no overlap between test folds."""

    def run(self, model: Any, feature_df: pd.DataFrame) -> Dict:
        """Run 4-fold walk-forward CV.

        Refits the model from scratch for each fold using its current params
        (no HPO re-run).  Requires model.fit(df) and model.predict(df).
        """
        if "date" not in feature_df.columns:
            raise ValueError("feature_df must have a 'date' column")

        feature_df = feature_df.copy()
        feature_df["date"] = pd.to_datetime(feature_df["date"])
        max_date = feature_df["date"].max()

        fold_results: List[Dict] = []

        for fold in range(FOLDS):
            test_end = max_date - timedelta(days=fold * FOLD_HORIZON)
            test_start = test_end - timedelta(days=FOLD_HORIZON - 1)

            train_df = feature_df[feature_df["date"] < test_start].copy()
            test_df = feature_df[
                (feature_df["date"] >= test_start) & (feature_df["date"] <= test_end)
            ].copy()

            if train_df.empty or test_df.empty:
                logger.warning("Fold %d: empty split - skipping", fold)
                continue

            logger.info(
                "Fold %d: train up to %s | test %s -> %s (%d rows)",
                fold,
                (test_start - timedelta(days=1)).date(),
                test_start.date(),
                test_end.date(),
                len(test_df),
            )

            try:
                fold_model = deepcopy(model)
            except Exception:
                fold_model = model  # fallback if model cannot be deep-copied

            fold_model.fit(train_df)
            preds = fold_model.predict(test_df)
            metrics = self._compute_fold_metrics(preds, test_df)
            fold_results.append({"fold": fold, **metrics})
            logger.info(
                "  Fold %d MAPE=%.4f coverage=%.3f",
                fold, metrics["mape"], metrics["coverage"],
            )

        if not fold_results:
            return {
                "model": type(model).__name__,
                "folds": [],
                "avg_mape": None,
                "avg_rmse": None,
                "avg_coverage": None,
                "avg_business_cost": None,
            }

        avg_mape = float(np.mean([r["mape"] for r in fold_results]))
        avg_rmse = float(np.mean([r["rmse"] for r in fold_results]))
        avg_coverage = float(np.mean([r["coverage"] for r in fold_results]))
        avg_bc = float(np.mean([r["business_cost"] for r in fold_results]))

        summary = {
            "model": type(model).__name__,
            "folds": fold_results,
            "avg_mape": avg_mape,
            "avg_rmse": avg_rmse,
            "avg_coverage": avg_coverage,
            "avg_business_cost": avg_bc,
        }
        logger.info(
            "Backtest complete: avg_mape=%.4f avg_coverage=%.3f avg_bc=%.2f",
            avg_mape, avg_coverage, avg_bc,
        )
        return summary

    # -- Metrics --------------------------------------------------------------

    @staticmethod
    def _compute_fold_metrics(preds: List[Dict], actuals_df: pd.DataFrame) -> Dict:
        """Compute MAPE, RMSE, interval coverage, and business cost for one fold."""
        actuals_df = actuals_df.copy()
        actuals_df["date"] = pd.to_datetime(actuals_df["date"])
        act_map = {
            (str(r["item_id"]), str(r["store_id"]), pd.Timestamp(r["date"]).date()): float(r["sales"])
            for _, r in actuals_df.iterrows()
            if "sales" in actuals_df.columns
        }

        act, fc, lo, hi = [], [], [], []
        for p in preds:
            ds = p["date"]
            if hasattr(ds, "date"):
                ds = ds.date()
            key = (p["item_id"], p["store_id"], ds)
            if key in act_map:
                act.append(act_map[key])
                fc.append(p["forecast"])
                lo.append(p["lower_80"])
                hi.append(p["upper_80"])

        if not act:
            return {"mape": 0.0, "rmse": 0.0, "coverage": 0.0, "business_cost": 0.0, "n": 0}

        act = np.array(act, dtype=float)
        fc = np.array(fc, dtype=float)
        lo = np.array(lo, dtype=float)
        hi = np.array(hi, dtype=float)

        mape = float(np.mean(np.abs(act - fc) / np.maximum(act, 1.0))) * 100.0
        rmse = float(np.sqrt(np.mean((act - fc) ** 2)))
        coverage = float(np.mean((act >= lo) & (act <= hi)))
        under = np.maximum(act - fc, 0.0)
        over = np.maximum(fc - act, 0.0)
        business_cost = float(np.sum(under * BUSINESS_COST_UNDER + over * BUSINESS_COST_OVER))

        return {
            "mape": mape,
            "rmse": rmse,
            "coverage": coverage,
            "business_cost": business_cost,
            "n": len(act),
        }

    # -- Persistence ----------------------------------------------------------

    def save(self, results: Dict, model_name: str) -> Path:
        """Save results JSON to experiments/backtest_results/."""
        from datetime import datetime
        ts = datetime.utcnow().strftime("%Y%m%dT%H%M%S")
        out_dir = Path("experiments/backtest_results")
        out_dir.mkdir(parents=True, exist_ok=True)
        path = out_dir / f"{model_name}_{ts}.json"
        path.write_text(json.dumps(results, indent=2, default=str))
        logger.info("Backtest results saved -> %s", path)
        return path

    def save_html(self, results: Dict, model_name: str) -> Path:
        """Save HTML visual report to experiments/backtest_results/."""
        from datetime import datetime
        ts = datetime.utcnow().strftime("%Y%m%dT%H%M%S")
        out_dir = Path("experiments/backtest_results")
        out_dir.mkdir(parents=True, exist_ok=True)
        path = out_dir / f"{model_name}_{ts}.html"
        path.write_text(self._render_html(results, model_name), encoding="utf-8")
        logger.info("Backtest HTML report saved -> %s", path)
        return path

    @staticmethod
    def _render_html(results: Dict, model_name: str) -> str:
        """Generate a self-contained HTML visual backtest report."""
        from datetime import datetime

        folds = results.get("folds", [])
        avg_mape = results.get("avg_mape")
        avg_rmse = results.get("avg_rmse")
        avg_coverage = results.get("avg_coverage")
        avg_bc = results.get("avg_business_cost")
        generated_at = datetime.utcnow().strftime("%Y-%m-%d %H:%M UTC")
        n_folds = len(folds)

        def fmt_num(v, dec=2, suffix=""):
            return f"{v:.{dec}f}{suffix}" if v is not None else "N/A"

        def cov_badge(cov):
            pct = (cov or 0) * 100
            cls = "good" if pct >= 78 else ("warn" if pct >= 70 else "bad")
            return f'<span class="badge badge-{cls}">{pct:.1f}%</span>'

        # Fold table rows
        rows_html = []
        for f in folds:
            rows_html.append(
                f"<tr>"
                f"<td>{f.get('fold', '?')}</td>"
                f"<td>{f.get('mape', 0):.4f}%</td>"
                f"<td>{f.get('rmse', 0):.4f}</td>"
                f"<td>{cov_badge(f.get('coverage', 0))}</td>"
                f"<td>{f.get('business_cost', 0):,.0f}</td>"
                f"<td>{f.get('n', 0):,}</td>"
                f"</tr>"
            )
        fold_table = (
            "\n".join(rows_html)
            if rows_html
            else "<tr><td colspan='6'>No fold data available</td></tr>"
        )

        # Bar chart builder
        def bars_html(metric_key, bar_cls, fmt_fn, target_frac=None):
            if not folds:
                return "<p>No data</p>"
            vals = [f.get(metric_key, 0) for f in folds]
            max_v = max(vals) if vals else 1.0
            parts = []
            for f in folds:
                v = f.get(metric_key, 0)
                pct = int(v / max_v * 100) if max_v > 0 else 0
                cls = bar_cls
                if metric_key == "coverage" and v < 0.78:
                    cls = bar_cls + " low"
                tgt = ""
                if target_frac is not None and max_v > 0:
                    tpct = min(int(target_frac / max_v * 100), 98)
                    tgt = f'<div class="tgt" style="left:{tpct}%;"></div>'
                parts.append(
                    f'<div class="br">'
                    f'<div class="bl">Fold {f.get("fold", "?")}</div>'
                    f'<div class="bt">{tgt}'
                    f'<div class="bf {cls}" style="width:{max(pct, 2)}%;"></div>'
                    f'</div>'
                    f'<div class="bv">{fmt_fn(v)}</div>'
                    f'</div>'
                )
            return "\n".join(parts)

        mape_bars = bars_html("mape", "m", lambda v: f"{v:.2f}%")
        cov_bars = bars_html("coverage", "c", lambda v: f"{v * 100:.1f}%", target_frac=0.78)
        cost_bars = bars_html("business_cost", "k", lambda v: f"{v:,.0f}")

        cov_display = (
            fmt_num((avg_coverage or 0) * 100, 1, "%")
            if avg_coverage is not None else "N/A"
        )

        css = (
            "body{font-family:Arial,sans-serif;margin:0;background:#f5f5f5;color:#333;}"
            ".hdr{background:#1a237e;color:#fff;padding:24px 32px;}"
            ".hdr h1{margin:0;font-size:20px;font-weight:600;}"
            ".hdr .meta{font-size:12px;opacity:.8;margin-top:5px;}"
            ".wrap{padding:24px 32px;max-width:860px;}"
            ".cards{display:flex;gap:14px;margin-bottom:24px;flex-wrap:wrap;}"
            ".card{background:#fff;border-radius:8px;padding:16px 20px;flex:1;min-width:140px;"
            "box-shadow:0 1px 3px rgba(0,0,0,.12);}"
            ".card .lbl{font-size:11px;text-transform:uppercase;color:#888;"
            "letter-spacing:.5px;margin-bottom:4px;}"
            ".card .val{font-size:24px;font-weight:bold;color:#1a237e;}"
            "section{background:#fff;border-radius:8px;padding:18px 22px;"
            "margin-bottom:18px;box-shadow:0 1px 3px rgba(0,0,0,.12);}"
            "section h2{margin:0 0 14px;font-size:13px;font-weight:700;color:#444;"
            "border-bottom:2px solid #e8eaf6;padding-bottom:8px;}"
            "table{width:100%;border-collapse:collapse;font-size:13px;}"
            "th{text-align:left;padding:7px 10px;background:#f5f5f5;color:#555;"
            "font-weight:600;border-bottom:2px solid #ddd;}"
            "td{padding:7px 10px;border-bottom:1px solid #f0f0f0;}"
            "tr:last-child td{border-bottom:none;}"
            "tr:hover td{background:#fafafa;}"
            ".badge{display:inline-block;padding:2px 7px;border-radius:10px;"
            "font-size:11px;font-weight:600;}"
            ".badge-good{background:#e8f5e9;color:#2e7d32;}"
            ".badge-warn{background:#fff3e0;color:#e65100;}"
            ".badge-bad{background:#ffebee;color:#c62828;}"
            ".br{display:flex;align-items:center;gap:8px;margin:5px 0;}"
            ".bl{width:54px;font-size:12px;color:#666;text-align:right;flex-shrink:0;}"
            ".bt{flex:1;background:#f0f0f0;border-radius:4px;height:20px;position:relative;}"
            ".bf{height:100%;border-radius:4px;}"
            ".bf.m{background:#3949ab;}"
            ".bf.c{background:#43a047;}"
            ".bf.c.low{background:#e53935;}"
            ".bf.k{background:#fb8c00;}"
            ".tgt{position:absolute;top:-3px;bottom:-3px;width:2px;background:#333;"
            "opacity:.55;z-index:1;border-radius:1px;}"
            ".bv{font-size:12px;color:#555;width:72px;flex-shrink:0;}"
            ".note{font-size:11px;color:#888;margin:8px 0 0;}"
        )

        html = (
            "<!DOCTYPE html>\n"
            "<html lang=\"en\">\n"
            "<head>\n"
            "  <meta charset=\"utf-8\">\n"
            "  <meta name=\"viewport\" content=\"width=device-width,initial-scale=1\">\n"
            f"  <title>Backtest - {model_name}</title>\n"
            f"  <style>{css}</style>\n"
            "</head>\n"
            "<body>\n"
            "  <div class=\"hdr\">\n"
            f"    <h1>Walk-Forward Backtest: {model_name}</h1>\n"
            f"    <div class=\"meta\">Generated {generated_at} | {n_folds} folds x 28 days each</div>\n"
            "  </div>\n"
            "  <div class=\"wrap\">\n"
            "    <div class=\"cards\">\n"
            f"      <div class=\"card\"><div class=\"lbl\">Avg MAPE</div>"
            f"<div class=\"val\">{fmt_num(avg_mape, 2, '%')}</div></div>\n"
            f"      <div class=\"card\"><div class=\"lbl\">Avg RMSE</div>"
            f"<div class=\"val\">{fmt_num(avg_rmse, 2)}</div></div>\n"
            f"      <div class=\"card\"><div class=\"lbl\">Avg Coverage</div>"
            f"<div class=\"val\">{cov_display}</div></div>\n"
            f"      <div class=\"card\"><div class=\"lbl\">Avg Biz Cost</div>"
            f"<div class=\"val\">{fmt_num(avg_bc, 0)}</div></div>\n"
            "    </div>\n"
            "    <section>\n"
            "      <h2>Per-Fold Metrics</h2>\n"
            "      <table>\n"
            "        <tr><th>Fold</th><th>MAPE (%)</th><th>RMSE</th>"
            "<th>Coverage</th><th>Biz Cost</th><th>Samples</th></tr>\n"
            f"        {fold_table}\n"
            "      </table>\n"
            "    </section>\n"
            "    <section>\n"
            "      <h2>MAPE per Fold (lower is better)</h2>\n"
            f"      {mape_bars}\n"
            "    </section>\n"
            "    <section>\n"
            "      <h2>Coverage per Fold (target: 78%+, dashed line)</h2>\n"
            f"      {cov_bars}\n"
            "      <p class=\"note\">Green = at/above 78% target. Red = below target. "
            "Dashed line marks the 78% minimum.</p>\n"
            "    </section>\n"
            "    <section>\n"
            "      <h2>Business Cost per Fold (lower is better)</h2>\n"
            f"      {cost_bars}\n"
            "      <p class=\"note\">"
            "Cost = underforecast_units x 2.0 + overforecast_units x 0.5</p>\n"
            "    </section>\n"
            "  </div>\n"
            "</body>\n"
            "</html>"
        )
        return html
