/** All TypeScript interfaces matching API response schemas. */

export interface ForecastPoint {
  date: string;
  forecast: number;
  lower_80: number;
  upper_80: number;
  model: string;
  is_override: boolean;
}

export interface ForecastResponse {
  item_id: string;
  store_id: string;
  forecasts: ForecastPoint[];
}

export interface AccuracyMetric {
  store_id?: string | null;
  item_id?: string | null;
  mape: number;
  rmse?: number | null;
  bias: number;
  interval_coverage?: number | null;
  n_samples: number;
}

export interface AccuracyResponse {
  metrics: AccuracyMetric[];
  computed_at: string;
}

export interface DriftAlert {
  id: string;
  created_at: string;
  store_id: string;
  item_id: string;
  drift_type: string;
  psi_score: number;
  severity: "LOW" | "MEDIUM" | "HIGH";
  resolved: boolean;
  resolved_at?: string | null;
  agent_decision_id?: string | null;
}

export interface AgentDecision {
  id: string;
  timestamp: string;
  node: string;
  decision: string;
  rationale?: string | null;
  root_cause?: string | null;
  outcome: string;
  mape_before?: number | null;
  mape_after?: number | null;
  openai_tokens_used?: number | null;
  run_id?: string | null;
}

export interface ReviewQueueItem {
  id: string;
  created_at: string;
  alert_type: string;
  agent_recommendation: string;
  context: Record<string, unknown>;
  status: "PENDING" | "APPROVED" | "REJECTED";
}

export interface ModelRegistryEntry {
  id: string;
  model_name: string;
  version: string;
  is_champion: boolean;
  mape: number;
  rmse: number;
  interval_coverage: number;
  training_mode: string;
  promoted_at?: string | null;
  run_id: string;
}

export interface KPIResponse {
  period: string;
  window: { start: string; end: string };
  mape_avg: number | null;
  mape_by_store: Record<string, number>;
  agent_decisions: number;
  models_retrained: number;
  human_review_routed: number;
  drift_events: number;
  overrides_applied: number;
  review_queue: {
    total: number;
    approved: number;
    rejected: number;
    pending: number;
  };
}

export interface AgentEvent {
  event_type: string;
  timestamp: string;
  severity: "INFO" | "WARNING" | "CRITICAL";
  message: string;
  payload: Record<string, unknown>;
}

export interface CircuitBreakerState {
  consecutive_failures: number;
  is_open: boolean;
}

export interface PaginatedResponse<T> {
  items: T[];
  total: number;
  page: number;
  page_size: number;
}

export interface ForecastOverride {
  id: string;
  item_id: string;
  store_id: string;
  override_date: string;
  model_forecast: number;
  override_value: number;
  reason: string;
  notes?: string | null;
  created_at: string;
  actual_value?: number | null;
  override_mape?: number | null;
  model_mape?: number | null;
}

export interface ForecastActual {
  date: string;
  actual: number;
}

export interface Token {
  access_token: string;
  token_type: string;
}

export interface ModelBenchmarkBaseline {
  name: string;
  description: string;
  algorithm: string;
  mape: number;
  rmse: number | null;
  interval_coverage: number;
  source: string;
  is_live: boolean;
}

export interface ModelBenchmarkChampion {
  model_name: string;
  version: string;
  mape: number;
  rmse: number;
  interval_coverage: number;
  promoted_at: string | null;
  is_live: boolean;
}

export interface ModelCVFold {
  fold: number;
  train_end: string;
  test_start: string;
  test_end: string;
  mape: number;
  rmse: number;
  coverage: number;
}

export interface ModelBenchmarkResponse {
  champion: ModelBenchmarkChampion;
  baselines: ModelBenchmarkBaseline[];
  cv_results: ModelCVFold[];
  features: string[];
  tuning: {
    optimizer: string;
    sampler: string;
    trials: number;
    objective: string;
    best_params: Record<string, number>;
  };
  business_impact: {
    mape_improvement_vs_arima_pct: number;
    mape_improvement_vs_prophet_pct: number;
    estimated_stockout_reduction_pct: number;
    estimated_holding_cost_reduction_pct: number;
    cost_model: string;
    promotion_threshold_mape_improvement: number;
    shadow_deployment_days: number;
  };
  methodology: {
    cv_strategy: string;
    no_leakage: string;
    promotion_rules: string[];
    dataset: string;
  };
}

export interface FairnessStoreSummary {
  mape_by_store: Record<string, number>;
  mean_mape: number | null;
  max_mape: number | null;
  min_mape: number | null;
  std_mape: number | null;
  fairness_score: number | null;
  outlier_threshold: number | null;
  outlier_stores: string[];
  alert_level: "OK" | "WARNING" | "CRITICAL" | null;
}

export interface FairnessCategorySummary {
  mape_by_category: Record<string, number>;
  mean_mape: number | null;
  max_category: string | null;
  min_category: string | null;
  fairness_score: number | null;
  max_disparity_pct: number | null;
  alert_level: "OK" | "WARNING" | "CRITICAL" | null;
}

export interface FairnessWeekPoint {
  week: string;
  mean_mape: number | null;
  max_mape: number | null;
  fairness_score: number | null;
}

export interface FairnessResponse {
  period: string;
  window: { start: string; end: string };
  total_decisions_analyzed: number;
  overall_rating: "EXCELLENT" | "GOOD" | "FAIR" | "POOR" | "UNKNOWN";
  store_fairness: FairnessStoreSummary;
  category_fairness: FairnessCategorySummary;
  temporal_fairness: FairnessWeekPoint[];
  methodology: {
    fairness_score_formula: string;
    fairness_score_interpretation: Record<string, string>;
    outlier_detection: string;
    data_source: string;
    pii_statement: string;
  };
}
