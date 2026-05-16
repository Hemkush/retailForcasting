"""Model registry: champion/challenger logic backed by MLflow Model Registry.

Promotion rules (from CLAUDE.md):
  - Challenger MAPE must beat champion MAPE by >= 2%
  - Prediction interval coverage must be >= 78%
  - Challenger run must exist in MLflow (run_id is validated)

Stage mapping:
  Production  → current champion
  Staging     → challenger under evaluation
  Archived    → demoted previous champions
"""

import logging
import os
from typing import Dict, List, Optional

logger = logging.getLogger(__name__)

CHAMPION_IMPROVEMENT_THRESHOLD = 0.02   # challenger must beat champion MAPE by >= 2%
COST_IMPROVEMENT_THRESHOLD = 0.01       # business cost must improve by >= 1%
MIN_INTERVAL_COVERAGE = 0.78            # 80% intervals must cover >= 78% of actuals


class ModelRegistry:
    """Champion/challenger model management via MLflow Model Registry."""

    def __init__(self, tracking_uri: Optional[str] = None) -> None:
        uri = tracking_uri or os.getenv(
            "MLFLOW_TRACKING_URI", "http://localhost:5001"
        )
        try:
            import mlflow
            mlflow.set_tracking_uri(uri)
            self._client = mlflow.tracking.MlflowClient(tracking_uri=uri)
            self._mlflow = mlflow
            logger.debug("MLflow registry connected: %s", uri)
        except ImportError as exc:
            raise ImportError("pip install mlflow") from exc

    # ── Read ──────────────────────────────────────────────────────────────────

    def get_champion(self, model_name: str) -> Optional[Dict]:
        """Return champion metadata dict or None if no champion exists."""
        try:
            versions = self._client.get_latest_versions(
                model_name, stages=["Production"]
            )
        except Exception:
            return None

        if not versions:
            return None

        mv = versions[0]
        run = self._client.get_run(mv.run_id)
        return {
            "model_name": model_name,
            "version": mv.version,
            "run_id": mv.run_id,
            "mape": run.data.metrics.get("mape"),
            "rmse": run.data.metrics.get("rmse"),
            "coverage": run.data.metrics.get("coverage"),
            "business_cost": run.data.metrics.get("business_cost"),
            "stage": mv.current_stage,
        }

    def list_versions(self, model_name: str) -> List[Dict]:
        """Return all registered versions for model_name, newest first."""
        try:
            all_versions = self._client.search_model_versions(f"name='{model_name}'")
        except Exception:
            return []

        rows = []
        for mv in sorted(all_versions, key=lambda v: int(v.version), reverse=True):
            rows.append({
                "version": mv.version,
                "run_id": mv.run_id,
                "stage": mv.current_stage,
                "status": mv.status,
            })
        return rows

    # ── Register ──────────────────────────────────────────────────────────────

    def register_challenger(
        self,
        run_id: str,
        model_name: str,
        artifact_path: str = "model",
    ) -> str:
        """Register a training run as a new model version in Staging.

        Returns the registered model version string.
        """
        model_uri = f"runs:/{run_id}/{artifact_path}"
        try:
            self._mlflow.register_model(model_uri, model_name)
        except Exception:
            # Registered model may not exist yet — mlflow.register_model creates it
            pass

        versions = self._client.get_latest_versions(model_name, stages=["None"])
        if not versions:
            logger.warning("Could not find newly registered version for run %s", run_id)
            return "0"

        # Move newest unassigned version to Staging
        mv = sorted(versions, key=lambda v: int(v.version), reverse=True)[0]
        self._client.transition_model_version_stage(
            name=model_name,
            version=mv.version,
            stage="Staging",
        )
        logger.info(
            "Challenger registered: %s v%s (run_id=%s) → Staging",
            model_name, mv.version, run_id,
        )
        return mv.version

    # ── Promote ───────────────────────────────────────────────────────────────

    def compare_and_promote(
        self,
        model_name: str,
        run_id: str,
        challenger_mape: float,
        challenger_coverage: float,
        champion_mape: Optional[float] = None,
    ) -> bool:
        """Evaluate challenger against champion and promote if criteria pass.

        Returns True if the challenger was promoted to Production.
        """
        champion = self.get_champion(model_name)

        # Coverage gate — non-negotiable
        if challenger_coverage < MIN_INTERVAL_COVERAGE:
            logger.warning(
                "Promotion rejected: coverage %.3f < %.3f threshold",
                challenger_coverage, MIN_INTERVAL_COVERAGE,
            )
            return False

        # If no champion yet, promote unconditionally (first model)
        if champion is None or champion.get("mape") is None:
            logger.info("No existing champion — promoting challenger directly")
            return self._do_promote(model_name, run_id)

        champ_mape = champion_mape or champion["mape"]
        relative_improvement = (champ_mape - challenger_mape) / max(champ_mape, 1e-9)

        if relative_improvement < CHAMPION_IMPROVEMENT_THRESHOLD:
            logger.info(
                "Promotion rejected: improvement %.4f < %.4f threshold "
                "(champion MAPE=%.4f challenger MAPE=%.4f)",
                relative_improvement, CHAMPION_IMPROVEMENT_THRESHOLD,
                champ_mape, challenger_mape,
            )
            return False

        logger.info(
            "Challenger qualifies: improvement=%.4f MAPE %.4f→%.4f coverage=%.3f",
            relative_improvement, champ_mape, challenger_mape, challenger_coverage,
        )
        return self._do_promote(model_name, run_id, old_champion_version=champion.get("version"))

    def _do_promote(
        self,
        model_name: str,
        run_id: str,
        old_champion_version: Optional[str] = None,
    ) -> bool:
        """Transition challenger version to Production; archive old champion."""
        # Find the Staging version for this run
        staging = self._client.get_latest_versions(model_name, stages=["Staging"])
        version = None
        for mv in staging:
            if mv.run_id == run_id:
                version = mv.version
                break

        if version is None:
            logger.warning("No Staging version found for run_id=%s", run_id)
            return False

        # Archive old champion
        if old_champion_version:
            self._client.transition_model_version_stage(
                name=model_name,
                version=old_champion_version,
                stage="Archived",
            )
            logger.info("Previous champion %s v%s archived", model_name, old_champion_version)

        # Promote challenger
        self._client.transition_model_version_stage(
            name=model_name,
            version=version,
            stage="Production",
        )
        logger.info("Promoted %s v%s to Production", model_name, version)
        return True

    # ── Rollback ──────────────────────────────────────────────────────────────

    def rollback(self, model_name: str, reason: str = "") -> None:
        """Demote current champion; restore the most-recent Archived version.

        Raises RuntimeError if there is no archived version to roll back to.
        """
        champion = self.get_champion(model_name)
        if champion is None:
            raise RuntimeError(f"No champion found for {model_name!r}")

        # Find most recent archived version to restore
        all_versions = self._client.search_model_versions(f"name='{model_name}'")
        archived = [
            v for v in all_versions
            if v.current_stage == "Archived" and v.version != champion["version"]
        ]
        if not archived:
            raise RuntimeError(
                f"No archived version to roll back to for {model_name!r}"
            )

        prev = sorted(archived, key=lambda v: int(v.version), reverse=True)[0]

        # Demote current champion to Archived
        self._client.transition_model_version_stage(
            name=model_name,
            version=champion["version"],
            stage="Archived",
        )
        # Restore previous champion to Production
        self._client.transition_model_version_stage(
            name=model_name,
            version=prev.version,
            stage="Production",
        )
        logger.warning(
            "Rollback: %s v%s demoted; v%s restored to Production. Reason: %s",
            model_name, champion["version"], prev.version, reason or "unspecified",
        )
