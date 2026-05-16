"""Shared MLflow utilities: required tags and autolog helpers."""

# Single source of truth for tags that must appear on every MLflow run.
# If dataset or feature pipeline versions change, update here only.
REQUIRED_TAGS = {
    "dataset_version": "m5_v1",
    "feature_set_version": "v1",
}


def enable_lgb_autolog() -> None:
    """Enable LightGBM autolog for a final training run.

    Must be called before opening mlflow.start_run() so that lgb.train()
    calls inside model.fit() log automatically to the active run.

    log_models=False because we serialise boosters ourselves via joblib
    and log the artifact manually; this avoids duplicate model artifacts
    and keeps our custom serialisation format in the registry.
    """
    try:
        import mlflow.lightgbm
        mlflow.lightgbm.autolog(
            log_models=False,
            log_datasets=False,
            silent=True,
        )
    except Exception:
        pass  # graceful if mlflow[lightgbm] extras not installed


def disable_lgb_autolog() -> None:
    """Disable LightGBM autolog.

    Call this before running Optuna HPO so that each trial's internal
    lgb.train() call does not create a separate MLflow run.
    """
    try:
        import mlflow.lightgbm
        mlflow.lightgbm.autolog(disable=True)
    except Exception:
        pass
