"""Walk-forward backtesting CLI.

Usage:
    python -m models.backtest --model lightgbm
    python -m models.backtest --model lightgbm --n-trials 50 --experiment phase3-baseline
    python -m models.backtest --model lightgbm --features-path data/features/m5_features.parquet

Notes:
    The backtester refits the model from scratch for each of 4 non-overlapping
    28-day folds.  Pass --n-trials to run Optuna HPO once before folding; the
    found best_params are reused across all folds without re-running HPO.

    ARIMA and Prophet use incompatible fit/predict interfaces and are not
    supported by this CLI.  Run their evaluations through models.train instead.
"""

import argparse
import logging
import sys
from pathlib import Path

logger = logging.getLogger(__name__)

FEATURES_PATH = Path("data/features/m5_features.parquet")


# -- LightGBM -----------------------------------------------------------------

def run_lightgbm(args: argparse.Namespace) -> None:
    from models.lightgbm_global import LightGBMGlobal
    from models.backtesting import WalkForwardBacktester

    features_path = Path(args.features_path)
    if not features_path.exists():
        logger.error(
            "Feature Parquet not found: %s\nRun: python -m pipelines.features",
            features_path,
        )
        sys.exit(1)

    logger.info("=== LightGBM Walk-Forward Backtest ===")
    model = LightGBMGlobal()

    logger.info("Loading features from %s...", features_path)
    df = LightGBMGlobal.load_features(features_path)
    logger.info(
        "Loaded %d rows | %s -> %s",
        len(df), df["date"].min().date(), df["date"].max().date(),
    )

    if args.n_trials > 0:
        logger.info("Running Optuna HPO (%d trials) before folding...", args.n_trials)
        model.tune(df, n_trials=args.n_trials, val_days=28)
        logger.info("HPO complete. best_params stored on model for all fold refits.")
    else:
        logger.info("Skipping HPO (--n-trials 0). Default params used per fold.")

    backtester = WalkForwardBacktester()
    logger.info("Starting walk-forward backtest (4 folds x 28 days)...")
    results = backtester.run(model, df)

    if results.get("avg_mape") is None:
        logger.error(
            "No fold results produced. Ensure the feature Parquet spans at least "
            "5*28=140 days so all 4 test windows have preceding training data."
        )
        sys.exit(1)

    logger.info(
        "Backtest complete: avg_mape=%.4f%% avg_rmse=%.4f "
        "avg_coverage=%.3f avg_biz_cost=%.0f",
        results["avg_mape"],
        results["avg_rmse"],
        results["avg_coverage"],
        results["avg_business_cost"],
    )

    json_path = backtester.save(results, "lightgbm_global")
    html_path = backtester.save_html(results, "lightgbm_global")
    logger.info("JSON report: %s", json_path)
    logger.info("HTML report: %s", html_path)

    if args.experiment:
        _log_to_mlflow(results, args.experiment, json_path, html_path)


def _log_to_mlflow(results: dict, experiment: str, json_path: Path, html_path: Path) -> None:
    try:
        import mlflow
        from models.mlflow_utils import REQUIRED_TAGS

        mlflow.set_experiment(experiment)
        with mlflow.start_run(run_name="lightgbm_backtest") as run:
            mlflow.set_tags({
                **REQUIRED_TAGS,
                "model_type": "lightgbm_global",
                "training_mode": "backtest",
                "triggered_by": "manual",
                "n_folds": str(len(results.get("folds", []))),
            })
            mlflow.log_metrics({
                "bt_avg_mape": results["avg_mape"],
                "bt_avg_rmse": results["avg_rmse"],
                "bt_avg_coverage": results["avg_coverage"],
                "bt_avg_business_cost": results["avg_business_cost"],
            })
            for fold in results.get("folds", []):
                i = fold.get("fold", 0)
                mlflow.log_metrics({
                    f"bt_fold{i}_mape": fold.get("mape", 0),
                    f"bt_fold{i}_coverage": fold.get("coverage", 0),
                    f"bt_fold{i}_business_cost": fold.get("business_cost", 0),
                })
            mlflow.log_artifact(str(json_path), artifact_path="backtest")
            mlflow.log_artifact(str(html_path), artifact_path="backtest")
            logger.info("MLflow run logged: run_id=%s", run.info.run_id)
    except Exception as exc:
        logger.warning("MLflow logging skipped: %s", exc)


# -- CLI ----------------------------------------------------------------------

def _build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        description="Walk-forward backtesting for Demand-IQ forecasting models",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=__doc__,
    )
    p.add_argument(
        "--model",
        choices=["lightgbm", "arima", "prophet"],
        required=True,
        help="Model type to backtest (arima/prophet not supported - see docstring)",
    )
    p.add_argument(
        "--experiment",
        default="demand-iq",
        help="MLflow experiment name for logging results (default: demand-iq)",
    )
    p.add_argument(
        "--features-path",
        default="data/features/m5_features.parquet",
        help="Path to feature Parquet (default: data/features/m5_features.parquet)",
    )
    p.add_argument(
        "--n-trials",
        type=int,
        default=0,
        help=(
            "Optuna HPO trials to run once before folding "
            "(default: 0 = skip HPO, use default params)"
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

    if args.model == "lightgbm":
        run_lightgbm(args)
    else:
        logger.error(
            "Model '%s' uses a different fit/predict interface and cannot be run "
            "through WalkForwardBacktester directly. Use --model lightgbm.",
            args.model,
        )
        sys.exit(1)


if __name__ == "__main__":
    main()
