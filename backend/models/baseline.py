"""ARIMA baseline model via StatsForecast - per store-item series."""

import logging
import pickle
from pathlib import Path
from typing import Dict, List, Optional

import numpy as np
import pandas as pd

logger = logging.getLogger(__name__)

MODEL_NAME = "arima_baseline"
FEATURES_PATH = Path("data/features/m5_features.parquet")
SEASON_LENGTH = 7  # weekly seasonality


class ARIMABaseline:
    """AutoARIMA via StatsForecast for per-series baseline forecasting.

    unique_id format used internally: "{item_id}|{store_id}"
    """

    def __init__(self, season_length: int = SEASON_LENGTH) -> None:
        self.season_length = season_length
        self._sf = None

    # -- Data helpers ---------------------------------------------------------

    @classmethod
    def load_series(
        cls,
        features_path: Path = FEATURES_PATH,
        sample_n: int = 0,
    ) -> pd.DataFrame:
        """Load feature Parquet into StatsForecast format [unique_id, ds, y]."""
        import duckdb

        path_s = str(features_path).replace("\\", "/")
        limit = f"LIMIT {sample_n}" if sample_n > 0 else ""
        con = duckdb.connect()
        df = con.execute(f"""
            SELECT
                item_id || '|' || store_id AS unique_id,
                date                        AS ds,
                CAST(sales AS DOUBLE)       AS y
            FROM read_parquet('{path_s}')
            ORDER BY unique_id, ds
            {limit}
        """).fetchdf()
        con.close()
        df["ds"] = pd.to_datetime(df["ds"])
        return df

    # -- Fit ------------------------------------------------------------------

    def fit(self, df: pd.DataFrame) -> None:
        """Fit AutoARIMA on DataFrame with columns [unique_id, ds, y]."""
        try:
            from statsforecast import StatsForecast
            from statsforecast.models import AutoARIMA
        except ImportError as exc:
            raise ImportError(
                "Install statsforecast: pip install statsforecast"
            ) from exc

        n_series = df["unique_id"].nunique()
        logger.info(
            "Fitting AutoARIMA on %d series (season_length=%d)...",
            n_series, self.season_length,
        )
        models = [AutoARIMA(season_length=self.season_length, nmodels=10, approximation=True)]
        self._sf = StatsForecast(models=models, freq="D", n_jobs=-1, verbose=False)
        self._sf.fit(df)
        logger.info("AutoARIMA fit complete")

    # -- Predict --------------------------------------------------------------

    def predict(self, horizon: int = 28) -> List[Dict]:
        """Return standard schema forecast dicts with lower_80 / upper_80."""
        if self._sf is None:
            raise RuntimeError("Model not fitted - call fit() first")

        fc = self._sf.predict(h=horizon, level=[80]).reset_index()
        results = []
        for _, row in fc.iterrows():
            uid = str(row["unique_id"])
            item_id, store_id = (uid.split("|", 1) if "|" in uid else (uid, ""))
            p50 = float(max(row["AutoARIMA"], 0.0))
            lo = float(max(row.get("AutoARIMA-lo-80", p50 * 0.8), 0.0))
            hi = float(max(row.get("AutoARIMA-hi-80", p50 * 1.2), 0.0))
            ds = row["ds"]
            results.append({
                "item_id": item_id,
                "store_id": store_id,
                "date": ds.date() if hasattr(ds, "date") else ds,
                "forecast": p50,
                "lower_80": lo,
                "upper_80": hi,
                "model_name": MODEL_NAME,
                "model_version": "v1",
            })
        return results

    # -- Evaluation -----------------------------------------------------------

    def evaluate(self, preds: List[Dict], actuals_df: pd.DataFrame) -> Dict:
        """Compute MAPE, RMSE, and 80% interval coverage against actuals_df."""
        actuals = {
            (str(r["item_id"]), str(r["store_id"]), r["date"]): float(r["sales"])
            for _, r in actuals_df.iterrows()
        }
        act, fc, lo, hi = [], [], [], []
        for p in preds:
            key = (p["item_id"], p["store_id"], p["date"])
            if key in actuals:
                act.append(actuals[key])
                fc.append(p["forecast"])
                lo.append(p["lower_80"])
                hi.append(p["upper_80"])

        act, fc, lo, hi = map(np.array, [act, fc, lo, hi])
        mape = float(np.mean(np.abs(act - fc) / np.maximum(act, 1))) * 100
        rmse = float(np.sqrt(np.mean((act - fc) ** 2)))
        coverage = float(np.mean((act >= lo) & (act <= hi)))
        return {"mape": mape, "rmse": rmse, "coverage": coverage, "n": len(act)}

    # -- Persistence ----------------------------------------------------------

    def save(self, path: str) -> None:
        with open(path, "wb") as f:
            pickle.dump(self, f)
        logger.info("ARIMABaseline saved -> %s", path)

    @classmethod
    def load(cls, path: str) -> "ARIMABaseline":
        with open(path, "rb") as f:
            obj = pickle.load(f)
        logger.info("ARIMABaseline loaded <- %s", path)
        return obj

    # -- MLflow ---------------------------------------------------------------

    def log_to_mlflow(
        self,
        mape: float,
        rmse: float,
        coverage: float = 0.0,
        experiment: str = "demand-iq",
    ) -> str:
        """Log run to MLflow; returns run_id."""
        try:
            import mlflow
            from models.mlflow_utils import REQUIRED_TAGS
            mlflow.set_experiment(experiment)
            with mlflow.start_run(run_name=MODEL_NAME) as run:
                mlflow.set_tags({
                    **REQUIRED_TAGS,
                    "model_type": MODEL_NAME,
                    "training_mode": "full",
                    "triggered_by": "manual",
                })
                mlflow.log_params({"season_length": self.season_length})
                mlflow.log_metrics({"mape": mape, "rmse": rmse, "coverage": coverage})
                logger.info(
                    "MLflow run logged run_id=%s mape=%.4f",
                    run.info.run_id, mape,
                )
                return run.info.run_id
        except Exception as exc:
            logger.warning("MLflow logging skipped: %s", exc)
            return ""
