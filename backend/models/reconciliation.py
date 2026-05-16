"""Hierarchical forecast reconciliation via StatsForecast MinT."""

from typing import Any, Dict, List


class HierarchicalReconciler:
    """Apply MinT reconciliation: SKU → store → region."""

    def reconcile(
        self,
        base_forecasts: Dict[str, List[float]],
        S_matrix: Any,
    ) -> Dict[str, List[float]]:
        """Return reconciled forecasts keyed by series id.

        Args:
            base_forecasts: {series_id: [forecast values]} at all hierarchy levels.
            S_matrix: summing matrix mapping bottom-level series to aggregates.
        """
        # TODO: from statsforecast.utils import AggregationInfo
        # TODO: apply MinT (shrinkage) reconciliation
        # TODO: return reconciled_forecasts dict
        return base_forecasts
