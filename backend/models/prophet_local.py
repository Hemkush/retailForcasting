"""Prophet local model - one model per store (not per item).

Aggregates all item sales within a store to a single daily total, then fits
Prophet for each of the 10 M5 stores.  Predictions are store-level totals;
item_id is set to "{store_id}_total" to satisfy the standard schema contract.
"""

import logging
import pickle
from pathlib import Path
from typing import Dict, List, Optional

import numpy as np
import pandas as pd

logger = logging.getLogger(__name__)

MODEL_NAME = "prophet_local"
FEATURES_PATH = Path("data/features/m5_features.parquet")
M5_STORE_IDS = [
    "CA_1", "CA_2", "CA_3", "CA_4",
    "TX_1", "TX_2", "TX_3",
    "WI_1", "WI_2", "WI_3",
]


class ProphetLocal:
    """Per-store Prophet model with multiplicative seasonality.

    Output item_id is set to "{store_id}_total" to indicate store-level
    aggregate forecasts rather than per-SKU predictions.
    """

    def __init__(self, seasonality_mode: str = "multiplicative") -> None:
        self.seasonality_mode = seasonality_mode
        self._models: Dict[str, object] = {}   # {store_id: Prophet}
        self._last_dates: Dict[str, pd.Timestamp] = {}

    # -- Data helpers ---------------------------------------------------------

    @classmethod
    def load_store_series(
        cls,
        features_path: Path = FEATURES_PATH,
        store_id: Optional[str] = None,
    ) -> pd.DataFrame:
        """Return DataFrame[store_id, ds, y] - daily store-level sales totals."""
        import duckdb

        path_s = str(features_path).replace("\\", "/")
        where = f"WHERE store_id = '{store_id}'" if store_id else ""
        con = duckdb.connect()
        df = con.execute(f"""
            SELECT
                store_id,
                date              AS ds,
                SUM(sales)        AS y
            FROM read_parquet('{path_s}')
            {where}
            GROUP BY store_id, date
            ORDER BY store_id, ds
        """).fetchdf()
        con.close()
        df["ds"] = pd.to_datetime(df["ds"])
        return df

    # -- Fit ------------------------------------------------------------------

    def fit(self, store_id: str, df: pd.DataFrame) -> None:
        """Fit Prophet for one store. df must have [ds, y] columns."""
        try:
            from prophet import Prophet
        except ImportError as exc:
            raise ImportError("pip install prophet") from exc

        logger.info("Fitting Prophet for store %s (%d rows)...", store_id, len(df))
        model = Prophet(
            seasonality_mode=self.seasonality_mode,
            yearly_seasonality=True,
            weekly_seasonality=True,
            daily_seasonality=False,
            interval_width=0.8,
        )
        model.fit(df[["ds", "y"]])
        self._models[store_id] = model
        self._last_dates[store_id] = df["ds"].max()
        logger.info("Prophet fit complete for %s", store_id)

    def fit_all(
        self,
        features_path: Path = FEATURES_PATH,
        store_ids: Optional[List[str]] = None,
    ) -> None:
        """Fit Prophet for every store in store_ids (default: all 10 M5 stores)."""
        targets = store_ids or M5_STORE_IDS
        store_df = self.load_store_series(features_path)
        for sid in targets:
            sub = store_df[store_df["store_id"] == sid].copy()
            if sub.empty:
                logger.warning("No data for store %s - skipping", sid)
                continue
            self.fit(sid, sub)

    # -- Predict --------------------------------------------------------------

    def predict(self, store_id: str, horizon: int = 28) -> List[Dict]:
        """Return standard schema forecast dicts for one store."""
        if store_id not in self._models:
            raise KeyError(f"No fitted model for store {store_id!r} - call fit() first")

        model = self._models[store_id]
        last_date = self._last_dates[store_id]
        future = model.make_future_dataframe(periods=horizon, freq="D")
        future = future[future["ds"] > last_date]
        fc = model.predict(future)

        results = []
        for _, row in fc.iterrows():
            ds = row["ds"]
            results.append({
                "item_id": f"{store_id}_total",
                "store_id": store_id,
                "date": ds.date() if hasattr(ds, "date") else ds,
                "forecast": float(max(row["yhat"], 0.0)),
                "lower_80": float(max(row["yhat_lower"], 0.0)),
                "upper_80": float(max(row["yhat_upper"], 0.0)),
                "model_name": MODEL_NAME,
                "model_version": "v1",
            })
        return results

    def predict_all(self, horizon: int = 28) -> List[Dict]:
        """Return combined standard schema forecasts for all fitted stores."""
        results = []
        for sid in self._models:
            results.extend(self.predict(sid, horizon))
        return results

    # -- Evaluation -----------------------------------------------------------

    def evaluate(
        self,
        preds: List[Dict],
        actuals_df: pd.DataFrame,
    ) -> Dict:
        """MAPE, RMSE, 80% coverage vs store-level actuals (columns: store_id, date, y)."""
        act_map = {
            (str(r["store_id"]), r["date"]): float(r["y"])
            for _, r in actuals_df.iterrows()
        }
        act, fc, lo, hi = [], [], [], []
        for p in preds:
            key = (p["store_id"], p["date"])
            if key in act_map:
                act.append(act_map[key])
                fc.append(p["forecast"])
                lo.append(p["lower_80"])
                hi.append(p["upper_80"])

        act, fc, lo, hi = map(np.array, [act, fc, lo, hi])
        mape = float(np.mean(np.abs(act - fc) / np.maximum(act, 1.0))) * 100.0
        rmse = float(np.sqrt(np.mean((act - fc) ** 2)))
        coverage = float(np.mean((act >= lo) & (act <= hi)))
        return {"mape": mape, "rmse": rmse, "coverage": coverage, "n": len(act)}

    # -- Persistence ----------------------------------------------------------

    def save(self, path: str) -> None:
        with open(path, "wb") as f:
            pickle.dump(self, f)
        logger.info("ProphetLocal saved -> %s", path)

    @classmethod
    def load(cls, path: str) -> "ProphetLocal":
        with open(path, "rb") as f:
            obj = pickle.load(f)
        logger.info("ProphetLocal loaded <- %s", path)
        return obj

    # -- MLflow ---------------------------------------------------------------

    def log_to_mlflow(
        self,
        mape_by_store: Dict[str, float],
        coverage_by_store: Optional[Dict[str, float]] = None,
        experiment: str = "demand-iq",
    ) -> str:
        """Log per-store MAPE and aggregate metrics to MLflow."""
        try:
            import mlflow
            from models.mlflow_utils import REQUIRED_TAGS

            mlflow.set_experiment(experiment)
            avg_mape = float(np.mean(list(mape_by_store.values()))) if mape_by_store else 0.0
            avg_cov = (
                float(np.mean(list(coverage_by_store.values())))
                if coverage_by_store else 0.0
            )

            with mlflow.start_run(run_name=MODEL_NAME) as run:
                mlflow.set_tags({
                    **REQUIRED_TAGS,
                    "model_type": MODEL_NAME,
                    "training_mode": "full",
                    "triggered_by": "manual",
                })
                mlflow.log_params({
                    "seasonality_mode": self.seasonality_mode,
                    "n_stores": len(self._models),
                })
                mlflow.log_metrics({"mape": avg_mape, "coverage": avg_cov})
                for sid, m in mape_by_store.items():
                    mlflow.log_metric(f"mape_{sid}", m)

                logger.info(
                    "MLflow run logged run_id=%s avg_mape=%.4f",
                    run.info.run_id, avg_mape,
                )
                return run.info.run_id
        except Exception as exc:
            logger.warning("MLflow logging skipped: %s", exc)
            return ""
