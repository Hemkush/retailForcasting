"""LightGBM global model - trained on all stores/items with lag features.

Three quantile models (p10/p50/p90) are trained on the best hyperparameters
found by Optuna (50 trials, p50 MAPE objective).  The p10/p90 models reuse
the tuned params with quantile loss, giving calibrated 80% prediction intervals.
"""

import logging
import os
import tempfile
from datetime import timedelta
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import numpy as np
import pandas as pd

logger = logging.getLogger(__name__)

MODEL_NAME = "lightgbm_global"
FEATURES_PATH = Path("data/features/m5_features.parquet")

# Numeric feature columns from the engineered Parquet
FEATURE_COLS = [
    "lag_1", "lag_7", "lag_14", "lag_28",
    "rolling_7d_mean", "rolling_28d_mean", "rolling_7d_std",
    "day_of_week", "week_of_year", "month", "year",
    "is_weekend", "days_to_holiday", "days_after_holiday",
    "snap_flag", "sell_price", "price_change_pct",
    "store_sales_7d",
    # label-encoded categoricals (appended during _prepare_xy)
    "dept_id_enc", "cat_id_enc", "state_id_enc",
    "event_name_1_enc", "event_type_1_enc",
    "event_name_2_enc", "event_type_2_enc",
]
CAT_COLS = [
    "dept_id", "cat_id", "state_id",
    "event_name_1", "event_type_1",
    "event_name_2", "event_type_2",
]
TARGET_COL = "sales"

DEFAULT_PARAMS: Dict = {
    "learning_rate": 0.05,
    "num_leaves": 63,
    "min_child_samples": 20,
    "subsample": 0.8,
    "colsample_bytree": 0.8,
    "reg_alpha": 0.1,
    "reg_lambda": 1.0,
    "n_jobs": -1,
    "verbose": -1,
    "seed": 42,
}
DEFAULT_N_ROUNDS = 500


class LightGBMGlobal:
    """Global LightGBM model with three quantile boosters (p10 / p50 / p90)."""

    def __init__(self, params: Optional[Dict] = None) -> None:
        self.params: Dict = {**DEFAULT_PARAMS, **(params or {})}
        self.best_params: Optional[Dict] = None
        self._models: Dict = {}          # {"p10": Booster, "p50": Booster, "p90": Booster}
        self._cat_categories: Dict = {}  # {col_name: list[str]}

    # -- Data helpers ---------------------------------------------------------

    @classmethod
    def load_features(cls, features_path: Path = FEATURES_PATH) -> pd.DataFrame:
        """Load full feature Parquet via DuckDB into pandas DataFrame."""
        import duckdb

        path_s = str(features_path).replace("\\", "/")
        con = duckdb.connect()
        df = con.execute(f"SELECT * FROM read_parquet('{path_s}')").fetchdf()
        con.close()
        df["date"] = pd.to_datetime(df["date"])
        return df

    def _prepare_xy(
        self,
        df: pd.DataFrame,
        fit_encoders: bool = False,
    ) -> Tuple[pd.DataFrame, Optional[pd.Series]]:
        """Label-encode categoricals, select feature columns, return (X, y)."""
        df = df.copy()
        for col in CAT_COLS:
            enc_col = f"{col}_enc"
            if col not in df.columns:
                df[enc_col] = -1
                continue
            filled = df[col].fillna("__missing__").astype(str)
            if fit_encoders:
                self._cat_categories[col] = sorted(filled.unique().tolist())
            cats = self._cat_categories.get(col, [])
            df[enc_col] = pd.Categorical(filled, categories=cats).codes

        avail = [c for c in FEATURE_COLS if c in df.columns]
        X = df[avail]
        y = df[TARGET_COL].astype(float) if TARGET_COL in df.columns else None
        return X, y

    # -- Hyperparameter tuning ------------------------------------------------

    def tune(
        self,
        train_df: pd.DataFrame,
        n_trials: int = 50,
        val_days: int = 28,
    ) -> Dict:
        """Run Optuna HPO (n_trials) to minimise validation MAPE.

        Fits label encoders once on train_df before starting.
        Returns the best hyperparameter dict (does NOT call fit()).
        """
        try:
            import lightgbm as lgb
            import optuna
        except ImportError as exc:
            raise ImportError("pip install lightgbm optuna") from exc

        max_date = train_df["date"].max()
        val_start = max_date - timedelta(days=val_days)
        tr = train_df[train_df["date"] < val_start]
        va = train_df[train_df["date"] >= val_start]

        X_tr, y_tr = self._prepare_xy(tr, fit_encoders=True)
        X_va, y_va = self._prepare_xy(va, fit_encoders=False)

        m_tr = y_tr.notna()
        m_va = y_va.notna()
        X_tr, y_tr = X_tr[m_tr], y_tr[m_tr]
        X_va, y_va = X_va[m_va], y_va[m_va]

        dtrain = lgb.Dataset(X_tr, label=y_tr, free_raw_data=False)
        dval = lgb.Dataset(X_va, label=y_va, reference=dtrain, free_raw_data=False)
        y_va_arr = y_va.values

        def objective(trial: "optuna.Trial") -> float:
            params = {
                "objective": "regression",
                "metric": "mape",
                "learning_rate": trial.suggest_float("learning_rate", 0.005, 0.2, log=True),
                "num_leaves": trial.suggest_int("num_leaves", 20, 300),
                "min_child_samples": trial.suggest_int("min_child_samples", 5, 100),
                "subsample": trial.suggest_float("subsample", 0.5, 1.0),
                "colsample_bytree": trial.suggest_float("colsample_bytree", 0.5, 1.0),
                "reg_alpha": trial.suggest_float("reg_alpha", 1e-8, 10.0, log=True),
                "reg_lambda": trial.suggest_float("reg_lambda", 1e-8, 10.0, log=True),
                "n_jobs": -1,
                "verbose": -1,
                "seed": 42,
            }
            cbs = [lgb.early_stopping(50, verbose=False), lgb.log_evaluation(period=-1)]
            booster = lgb.train(
                params, dtrain,
                num_boost_round=500,
                valid_sets=[dval],
                callbacks=cbs,
            )
            preds = np.maximum(booster.predict(X_va), 0.0)
            return float(np.mean(np.abs(y_va_arr - preds) / np.maximum(y_va_arr, 1.0))) * 100.0

        optuna.logging.set_verbosity(optuna.logging.WARNING)
        study = optuna.create_study(
            direction="minimize",
            sampler=optuna.samplers.TPESampler(seed=42),
        )
        logger.info("Starting Optuna HPO (%d trials)...", n_trials)
        study.optimize(objective, n_trials=n_trials, show_progress_bar=True)

        best = study.best_params
        logger.info("HPO done. Best MAPE=%.4f%% | %s", study.best_value, best)
        self.best_params = best
        return best

    # -- Fit ------------------------------------------------------------------

    def fit(
        self,
        train_df: pd.DataFrame,
        params: Optional[Dict] = None,
        n_rounds: int = DEFAULT_N_ROUNDS,
    ) -> None:
        """Train p10 / p50 / p90 quantile boosters using given params."""
        try:
            import lightgbm as lgb
        except ImportError as exc:
            raise ImportError("pip install lightgbm") from exc

        base = {**DEFAULT_PARAMS, **(params or self.best_params or {})}
        X_tr, y_tr = self._prepare_xy(train_df, fit_encoders=(not bool(self._cat_categories)))
        mask = y_tr.notna()
        X_tr, y_tr = X_tr[mask], y_tr[mask]

        logger.info(
            "Training LightGBM on %d rows, %d features...", len(X_tr), X_tr.shape[1]
        )
        for name, alpha in [("p10", 0.1), ("p50", 0.5), ("p90", 0.9)]:
            q_params = {**base, "objective": "quantile", "alpha": alpha, "verbose": -1}
            dtrain = lgb.Dataset(X_tr, label=y_tr)
            self._models[name] = lgb.train(q_params, dtrain, num_boost_round=n_rounds)
            logger.info("  %s booster trained", name)

        logger.info("LightGBM fit complete")

    # -- Predict --------------------------------------------------------------

    def predict(self, feature_df: pd.DataFrame) -> List[Dict]:
        """Return standard schema dicts for every row in feature_df.

        feature_df must contain item_id, store_id, date plus feature columns.
        """
        if not self._models:
            raise RuntimeError("Model not fitted - call fit() first")

        X, _ = self._prepare_xy(feature_df, fit_encoders=False)
        p10 = np.maximum(self._models["p10"].predict(X), 0.0)
        p50 = np.maximum(self._models["p50"].predict(X), 0.0)
        p90 = np.maximum(self._models["p90"].predict(X), 0.0)

        results = []
        df_reset = feature_df.reset_index(drop=True)
        for i in range(len(df_reset)):
            row = df_reset.iloc[i]
            ds = row.get("date")
            results.append({
                "item_id": str(row.get("item_id", "")),
                "store_id": str(row.get("store_id", "")),
                "date": ds.date() if hasattr(ds, "date") else ds,
                "forecast": float(p50[i]),
                "lower_80": float(p10[i]),
                "upper_80": float(p90[i]),
                "model_name": MODEL_NAME,
                "model_version": "v1",
            })
        return results

    # -- Evaluation -----------------------------------------------------------

    def evaluate(self, preds: List[Dict], actuals_df: pd.DataFrame) -> Dict:
        """Compute MAPE, RMSE, 80% coverage, and business cost."""
        act_map = {
            (
                str(r["item_id"]),
                str(r["store_id"]),
                r["date"].date() if hasattr(r["date"], "date") else r["date"],
            ): float(r["sales"])
            for _, r in actuals_df.iterrows()
        }
        act, fc, lo, hi = [], [], [], []
        for p in preds:
            key = (p["item_id"], p["store_id"], p["date"])
            if key in act_map:
                a = act_map[key]
                act.append(a)
                fc.append(p["forecast"])
                lo.append(p["lower_80"])
                hi.append(p["upper_80"])

        act, fc, lo, hi = map(np.array, [act, fc, lo, hi])
        mape = float(np.mean(np.abs(act - fc) / np.maximum(act, 1.0))) * 100.0
        rmse = float(np.sqrt(np.mean((act - fc) ** 2)))
        coverage = float(np.mean((act >= lo) & (act <= hi)))
        under = np.maximum(act - fc, 0.0)
        over = np.maximum(fc - act, 0.0)
        business_cost = float(np.sum(under * 2.0 + over * 0.5))
        return {
            "mape": mape,
            "rmse": rmse,
            "coverage": coverage,
            "business_cost": business_cost,
            "n": len(act),
        }

    # -- Persistence ----------------------------------------------------------

    def save(self, path: str) -> None:
        """Serialise model to a single joblib file."""
        import joblib

        data = {
            "models_str": {
                q: b.model_to_string() for q, b in self._models.items()
            },
            "cat_categories": self._cat_categories,
            "best_params": self.best_params,
            "params": self.params,
        }
        joblib.dump(data, path)
        logger.info("LightGBMGlobal saved -> %s", path)

    def load(self, path: str) -> None:
        """Restore model from a joblib file."""
        import joblib
        import lightgbm as lgb

        data = joblib.load(path)
        self._models = {}
        for q, model_str in data["models_str"].items():
            with tempfile.NamedTemporaryFile(
                suffix=".txt", delete=False, mode="w", encoding="utf-8", newline="\n"
            ) as f:
                f.write(model_str)
                fname = f.name
            self._models[q] = lgb.Booster(model_file=fname)
            os.unlink(fname)
        self._cat_categories = data["cat_categories"]
        self.best_params = data.get("best_params")
        self.params = data.get("params", DEFAULT_PARAMS)
        logger.info("LightGBMGlobal loaded <- %s", path)

    # -- MLflow ---------------------------------------------------------------

    def log_to_mlflow(
        self,
        mape: float,
        rmse: float,
        coverage: float,
        business_cost: float = 0.0,
        experiment: str = "demand-iq",
    ) -> str:
        """Log run, params, metrics, and model artifact to MLflow.

        Convenience fallback for standalone use.  When training via
        models.train, the run is opened there so autolog fires inside it.
        """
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
                log_params = {**(self.best_params or {}), **self.params}
                mlflow.log_params({k: v for k, v in log_params.items() if not callable(v)})
                mlflow.log_metrics({
                    "mape": mape,
                    "rmse": rmse,
                    "coverage": coverage,
                    "business_cost": business_cost,
                })
                with tempfile.TemporaryDirectory() as tmpdir:
                    save_path = os.path.join(tmpdir, "lightgbm_global.joblib")
                    self.save(save_path)
                    mlflow.log_artifact(save_path, artifact_path="model")

                logger.info(
                    "MLflow run logged run_id=%s mape=%.4f coverage=%.3f",
                    run.info.run_id, mape, coverage,
                )
                return run.info.run_id
        except Exception as exc:
            logger.warning("MLflow logging skipped: %s", exc)
            return ""
