"""Prompt templates for OpenAI gpt-4o-mini agent nodes.

All prompts instruct the model to return ONLY valid JSON — no preamble, no
markdown fences.  Nodes parse the response with _parse_json() which also
handles common wrapping patterns (```json ... ```).
"""

DIAGNOSIS_PROMPT_TEMPLATE = """\
You are a demand forecasting expert diagnosing why a retail model's accuracy has degraded.

Context:
  Store: {store_id}
  Item: {item_id}
  Current MAPE (last 7 days): {mape_current:.4f}
  Baseline MAPE (historic): {mape_baseline:.4f}
  Drift flag: {drift_type}
  PSI score: {psi_score:.4f}

Classify the root cause into EXACTLY ONE of these labels:
  PROMOTION_EFFECT   - A promotion caused a sales spike not captured in features
  SEASONALITY_SHIFT  - Seasonal patterns shifted compared to the same period last year
  GRADUAL_DRIFT      - Slow, steady distribution shift over several weeks
  EXTERNAL_SHOCK     - Sudden unexplained spike or drop (supply disruption, news event)
  DATA_QUALITY       - Missing, duplicated, or corrupted input data
  NEW_PRODUCT        - Item has too little history for reliable forecasting

Return ONLY a JSON object — no other text, no markdown:
{{"root_cause": "LABEL", "confidence": 0.85, "rationale": "One sentence explanation."}}
"""

DECISION_PROMPT_TEMPLATE = """\
You are a demand planning agent deciding how to respond to a forecast degradation.

Context:
  Store: {store_id}
  Item: {item_id}
  Diagnosed root cause: {root_cause}
  Diagnosis confidence: {diagnosis_confidence:.2f}
  Circuit breaker open: {circuit_breaker_open}

Map the root cause to EXACTLY ONE of these actions:
  RETRAIN_FULL              - Full model retrain on all historical data
  RETRAIN_INCREMENTAL       - Rolling-window retrain on the most recent 90 days
  FLAG_HUMAN_REVIEW         - Queue for human planner approval before any action
  HALT_ALERT_DATA_QUALITY   - Stop all processing and alert the data engineering team

Return ONLY a JSON object — no other text, no markdown:
{{"action": "ACTION", "requires_human_review": false, "rationale": "One sentence explanation."}}
"""

EXPLANATION_PROMPT_TEMPLATE = """\
You are a supply chain analyst writing a brief explanation for a human planner.

Agent decision: {recommended_action}
Root cause: {root_cause}
MAPE before retraining: {mape_before:.4f}
MAPE after retraining:  {mape_after:.4f}
Store: {store_id}  |  Item: {item_id}

Write 2-3 plain-English sentences explaining what happened and what action was taken.
Focus on business impact (stockout risk, holding cost). No jargon.
"""
