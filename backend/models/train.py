"""Training entry point for all demand-IQ forecasting models.

Usage:
    python -m models.train --model lightgbm --experiment phase3-baseline
    python -m models.train --model lightgbm --n-trials 50 --holdout-days 28
    python -m models.train --model arima    --experiment phase3-baseline
    python -m models.train --model prophet  --experiment phase3-baseline
    python -m models.train --model lightgbm --skip-backtest --skip-register
"""

import argparse
import logging
import os
import sys
import tempfile
from datetime import timedelta
from pathlib import Path

logger = logging.getLogger(__name__)

FEATURES_PATH = Path("data/features/m5_features.parquet")


# -- LightGBM -----------------------------------------------------------------

def train_lightgbm(args: argparse.Namespace) -> None:
    import mlflow
    from models.lightgbm_global import LightGBMGlobal
    from models.backtesting import WalkForwardBacktester
    from models.registry import ModelRegistry
    from models.mlflow_utils import REQUIRED_TAGS, enable_lgb_autolog, disable_lgb_autolog

    MODEL_NAME = "lightgbm_global"

    features_path = Path(args.features_path)
    if not features_path.exists():
        logger.error("Feature Parquet not found: %s\nRun: python -m pipelines.features", features_path)
        sys.exit(1)

    logger.info("=== LightGBM Training ===")
    logger.info("Loading features from %s...", features_path)
    model = LightGBMGlobal()
    df = LightGBMGlobal.load_features(features_path)

    # Optional store-level subset (--stores CA_1,CA_2)
    selected_stores = [s.strip() for s in args.stores.split(",") if s.strip()] if args.stores else []
    if selected_stores:
        df = df[df["store_id"].isin(selected_stores)].copy()
        logger.info("Filtered to stores %s", selected_stores)

    logger.info("Loaded %d rows, date range %s -> %s", len(df), df["date"].min().date(), df["date"].max().date())

    max_date = df["date"].max()
    holdout_start = max_date - timedelta(days=args.holdout_days)
    train_df = df[df["date"] < holdout_start].copy()
    holdout_df = df[df["date"] >= holdout_start].copy()
    logger.info(
        "Train: %d rows (up to %s) | Holdout: %d rows (%s -> %s)",
        len(train_df), (holdout_start - timedelta(days=1)).date(),
        len(holdout_df), holdout_start.date(), max_date.date(),
    )

    # HPO: disable autolog so every Optuna trial does not create its own run
    best_params = None
    if args.n_trials > 0:
        disable_lgb_autolog()
        logger.info("Running Optuna HPO (%d trials)...", args.n_trials)
        best_params = model.tune(train_df, n_trials=args.n_trials, val_days=28)
    else:
        logger.info("Skipping HPO (--n-trials 0) -- using default params")

    # Enable autolog before opening the run so lgb.train() inside model.fit()
    # logs params and training metrics directly to our run (not a throwaway one).
    enable_lgb_autolog()
    mlflow.set_experiment(args.experiment)

    run_id = ""
    metrics: dict = {}
    with mlflow.start_run(run_name=MODEL_NAME) as run:
        run_id = run.info.run_id

        mlflow.set_tags({
            **REQUIRED_TAGS,
            "model_type": MODEL_NAME,
            "training_mode": "full",
            "triggered_by": "manual",
        })

        if best_params:
            mlflow.log_params({f"hpo_{k}": v for k, v in best_params.items()})

        # Fit inside the active run: autolog captures each lgb.train() call
        logger.info("Fitting final model on full training set...")
        model.fit(train_df, params=best_params)

        logger.info("Evaluating on holdout set...")
        preds = model.predict(holdout_df)
        metrics = model.evaluate(preds, holdout_df)
        mlflow.log_metrics({
            "mape": metrics["mape"],
            "rmse": metrics["rmse"],
            "coverage": metrics["coverage"],
            "business_cost": metrics["business_cost"],
        })
        logger.info(
            "Holdout -- MAPE=%.4f%% RMSE=%.4f Coverage=%.3f BizCost=%.2f",
            metrics["mape"], metrics["rmse"], metrics["coverage"], metrics["business_cost"],
        )

        # Save custom joblib artifact so the registry can load it later
        with tempfile.TemporaryDirectory() as tmpdir:
            save_path = os.path.join(tmpdir, f"{MODEL_NAME}.joblib")
            model.save(save_path)
            mlflow.log_artifact(save_path, artifact_path="model")

    logger.info("MLflow run logged: run_id=%s", run_id)

    # Optional walk-forward backtest
    if not args.skip_backtest:
        logger.info("Running walk-forward backtest (4 folds x 28 days)...")
        backtester = WalkForwardBacktester()
        bt_results = backtester.run(model, df)
        bt_path = backtester.save(bt_results, "lightgbm_global")
        logger.info("Backtest avg_mape=%.4f -- results saved to %s", bt_results["avg_mape"], bt_path)

    # Register as challenger and evaluate for promotion
    if not args.skip_register and run_id:
        logger.info("Registering challenger in MLflow Model Registry...")
        registry = ModelRegistry()
        try:
            version = registry.register_challenger(
                run_id=run_id,
                model_name="lightgbm_global",
                artifact_path="model",
            )
            promoted = registry.compare_and_promote(
                model_name="lightgbm_global",
                run_id=run_id,
                challenger_mape=metrics["mape"],
                challenger_coverage=metrics["coverage"],
            )
            logger.info("Challenger v%s %s.", version, "PROMOTED to Production" if promoted else "stays in Staging")
        except Exception as exc:
            logger.warning("Registry step failed (MLflow may not be running): %s", exc)

    logger.info("LightGBM training complete.")


# ── ARIMA ─────────────────────────────────────────────────────────────────────

def train_arima(args: argparse.Namespace) -> None:
    from models.baseline import ARIMABaseline

    features_path = Path(args.features_path)
    if not features_path.exists():
        logger.error("Feature Parquet not found: %s", features_path)
        sys.exit(1)

    logger.info("=== ARIMA Baseline Training ===")
    sample_n = args.sample_n if hasattr(args, "sample_n") else 0
    logger.info("Loading series%s…", f" (sample={sample_n})" if sample_n else "")
    df = ARIMABaseline.load_series(features_path, sample_n=sample_n)
    logger.info("Loaded %d rows, %d unique series", len(df), df["unique_id"].nunique())

    # Holdout: use last holdout_days per series for evaluation
    max_date = df["ds"].max()
    holdout_start = max_date - timedelta(days=args.holdout_days)
    train_df = df[df["ds"] < holdout_start].copy()
    holdout_df = df[df["ds"] >= holdout_start].copy()

    model = ARIMABaseline(season_length=7)
    logger.info("Fitting AutoARIMA on %d series…", train_df["unique_id"].nunique())
    model.fit(train_df)

    logger.info("Predicting %d-day horizon…", args.holdout_days)
    preds = model.predict(horizon=args.holdout_days)

    # Build actuals DataFrame in standard format for evaluate()
    actuals_wide = holdout_df.copy()
    actuals_wide[["item_id", "store_id"]] = actuals_wide["unique_id"].str.split("|", expand=True)
    actuals_wide = actuals_wide.rename(columns={"y": "sales", "ds": "date"})
    actuals_wide["date"] = actuals_wide["date"].dt.date

    metrics = model.evaluate(preds, actuals_wide)
    logger.info(
        "Holdout — MAPE=%.4f%% RMSE=%.4f Coverage=%.3f",
        metrics["mape"], metrics["rmse"], metrics["coverage"],
    )

    run_id = model.log_to_mlflow(
        mape=metrics["mape"],
        rmse=metrics["rmse"],
        coverage=metrics["coverage"],
        experiment=args.experiment,
    )
    logger.info("ARIMA training complete. MLflow run_id=%s", run_id)


# ── Prophet ───────────────────────────────────────────────────────────────────

def train_prophet(args: argparse.Namespace) -> None:
    from models.prophet_local import ProphetLocal

    features_path = Path(args.features_path)
    if not features_path.exists():
        logger.error("Feature Parquet not found: %s", features_path)
        sys.exit(1)

    logger.info("=== Prophet Local Training ===")
    model = ProphetLocal(seasonality_mode="multiplicative")

    logger.info("Loading store-level series…")
    store_df = ProphetLocal.load_store_series(features_path)
    max_date = store_df["ds"].max()
    holdout_start = max_date - timedelta(days=args.holdout_days)

    stores = sorted(store_df["store_id"].unique().tolist())
    logger.info("Fitting Prophet for %d stores…", len(stores))

    mape_by_store: dict = {}
    cov_by_store: dict = {}
    for sid in stores:
        sub = store_df[
            (store_df["store_id"] == sid) & (store_df["ds"] < holdout_start)
        ].copy()
        if sub.empty:
            continue
        model.fit(sid, sub)

        # Evaluate on holdout
        preds = model.predict(sid, horizon=args.holdout_days)
        holdout = store_df[
            (store_df["store_id"] == sid) & (store_df["ds"] >= holdout_start)
        ].copy()
        holdout["date"] = holdout["ds"].dt.date
        metrics = model.evaluate(preds, holdout)
        mape_by_store[sid] = metrics["mape"]
        cov_by_store[sid] = metrics["coverage"]
        logger.info("  %s MAPE=%.4f Coverage=%.3f", sid, metrics["mape"], metrics["coverage"])

    run_id = model.log_to_mlflow(
        mape_by_store=mape_by_store,
        coverage_by_store=cov_by_store,
        experiment=args.experiment,
    )
    import numpy as np
    logger.info(
        "Prophet training complete. Avg MAPE=%.4f | run_id=%s",
        float(np.mean(list(mape_by_store.values()))) if mape_by_store else 0.0,
        run_id,
    )


# ── CLI ───────────────────────────────────────────────────────────────────────

def _build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        description="Demand-IQ model training",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    p.add_argument(
        "--model",
        choices=["lightgbm", "arima", "prophet"],
        required=True,
        help="Model type to train",
    )
    p.add_argument(
        "--experiment",
        default="demand-iq",
        help="MLflow experiment name (default: demand-iq)",
    )
    p.add_argument(
        "--features-path",
        default="data/features/m5_features.parquet",
        help="Path to feature Parquet (default: data/features/m5_features.parquet)",
    )
    p.add_argument(
        "--holdout-days",
        type=int,
        default=28,
        help="Days to reserve as holdout for evaluation (default: 28)",
    )
    p.add_argument(
        "--n-trials",
        type=int,
        default=50,
        help="Optuna HPO trials for LightGBM (default: 50; 0 = skip HPO)",
    )
    p.add_argument(
        "--skip-backtest",
        action="store_true",
        help="Skip walk-forward backtest (speeds up training run)",
    )
    p.add_argument(
        "--skip-register",
        action="store_true",
        help="Skip MLflow Model Registry champion/challenger comparison",
    )
    p.add_argument(
        "--sample-n",
        type=int,
        default=0,
        help="ARIMA only: limit series rows for quick testing (0 = all rows)",
    )
    p.add_argument(
        "--stores",
        default="",
        help=(
            "Comma-separated store IDs to train on, e.g. CA_1,CA_2  "
            "(default: all stores in the feature file). "
            "M5 stores: CA_1 CA_2 CA_3 CA_4 TX_1 TX_2 TX_3 WI_1 WI_2 WI_3"
        ),
    )
    return p


def main() -> None:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s  %(levelname)-8s  %(message)s",
        datefmt="%H:%M:%S",
    )
    args = _build_parser().parse_args()

    dispatch = {
        "lightgbm": train_lightgbm,
        "arima": train_arima,
        "prophet": train_prophet,
    }
    dispatch[args.model](args)


if __name__ == "__main__":
    main()
