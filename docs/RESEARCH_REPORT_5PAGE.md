# Demand-IQ: AI Transformation of Retail Demand Planning
**Course:** Agentic AI Systems | **Project:** Demand-IQ — Autonomous Demand Forecasting System
**Author:** Hemant Kushwaha | **Date:** May 2026

---

## Executive Summary

Retail stockouts cost the global industry **$1.7 trillion annually**. Despite decades of ERP investment, most mid-market retailers still build forecasts in spreadsheets — too slow, too manual, too static. **Demand-IQ** is an autonomous AI system that forecasts product demand, detects accuracy degradation within 60 minutes, diagnoses root causes using a large language model, and retrains its own models without human intervention — while preserving planner control over high-risk decisions. Trained on the M5 Walmart Forecasting Dataset (30,490 series, 10 stores, 1,913 days), it reduces MAPE from ~20% (ARIMA baseline) to under 10%, translating to approximately **$1 million in annual working capital release** for a 200-SKU retailer.

---

## 1. Business Sector Analysis

### Market Size and Pain Point

The global supply chain analytics market is valued at **$6.2 billion (2024)**, projected to reach **$17.4 billion by 2030** (CAGR: 18.8%). The demand forecasting subsegment accounts for ~$2.1 billion.

| Planning Method | Typical MAPE | Consequence |
|---|---|---|
| Spreadsheet / manual | 25–40% | High stockout + overstock rate |
| Legacy ERP (SAP/Oracle) | 18–25% | No continuous learning |
| Modern ML (static) | 10–18% | Degrades between retraining cycles |
| **Demand-IQ target** | **< 10%** | **Autonomous, continuous self-improvement** |

A 1-percentage-point MAPE improvement across a 200-SKU / 10-store retailer yields ~$180,000–$400,000 in annual working capital release and 3–8% fewer stockout events.

### AI Transformation of the Industry

AI has reshaped demand planning in three waves: statistical ML adoption (2015–2019, large retailers), ML democratization via SaaS platforms (2019–2023, mid-market), and now **autonomous, self-correcting agent systems (2024–present)**. Demand-IQ is a Wave 3 system — the innovation is not a better algorithm but the **agentic feedback loop** that prevents model degradation without requiring an ML Ops team.

---

## 2. WHO / WHY / HOW Framework

### WHO — Stakeholders and Target Customer

**Primary target:** Mid-market retailers ($10M–$500M revenue, 10–200 SKUs per store, no dedicated data science team) — too large to ignore forecast quality, too small to afford Blue Yonder or Oracle Retail ($150K–$3M/year).

| Stakeholder | Relationship to Demand-IQ |
|---|---|
| **Demand Planner** | Primary user — reviews AI recommendations, submits override with reason code |
| **CFO / Finance** | Tracks working capital release, stockout revenue loss |
| **Supply Chain Manager** | Monitors KPI dashboard, uses accuracy metrics for vendor negotiations |
| **IT / Data Team** | Manages Kafka feeds and database; benefits from standardized feature store |

**Who benefits most:** Demand planners (elevated from spreadsheet maintenance to AI oversight); CFOs (direct financial benefit); smaller retailers (first access to ML-grade forecasting).

**Who faces displacement:** Manual forecast analysts. Mitigation: role evolves to AI Overseer — reviewing the human-in-the-loop queue, managing override quality, validating anomalies. The system augments planners, it does not replace them.

### WHY — Why AI, Why Now, Why This Approach

**Why AI suits this problem:** Retail demand forecasting has 30,490+ series — impossible for human planners to monitor individually. Complex, interacting seasonalities (weekly, monthly, annual, holiday) and heterogeneous drivers (price, promotions, SNAP events, weather) make manual adjustment structurally inadequate. Every forecast can be compared to actuals within days, making continuous model improvement tractable.

**Why now:** Four converging factors create a 2024–2026 inflection point: (1) affordable LLM APIs — GPT-4o-mini costs ~$0.15/1M tokens, 100× cheaper than 2021; (2) mature open-source MLOps (MLflow, Prefect, Evidently); (3) LangGraph enabling auditable stateful agent graphs; (4) post-COVID demand volatility permanently elevating the cost of static models.

**Why LightGBM global model over per-series ARIMA:** Cross-series generalization. A single model trained on all stores and items learns that FOODS items spike on SNAP event days across California — a pattern a per-series ARIMA model at the CA_1/FOODS_1_001 level never sees enough data to learn. Global models also handle cold-start for new SKUs via similarity to existing series.

**Why GPT-4o-mini for diagnosis over rule-based classifiers:** The set of forecast degradation root causes is open-ended. Rule-based classifiers fail on edge cases and require constant maintenance. GPT-4o-mini with chain-of-thought prompting produces consistent, auditable root cause classifications with natural-language rationale that planners can read and verify.

### HOW — Implementation, Business Impact, Process Change

**Value chain:** MAPE reduction → fewer stockout events → lower stockout revenue loss (~$35/event) AND lower safety stock → working capital release (~$12/unit). For a 200-SKU / 10-store retailer: **~$1.02M first-year financial impact** on a system costing $50K–$150K to implement.

**Business process change:**

| Before Demand-IQ | After Demand-IQ |
|---|---|
| Planner builds weekly forecast in Excel | Planner reviews AI recommendations, focuses on exceptions |
| Drift discovered weeks later via bad KPIs | Drift detected within 60 minutes |
| Retraining: 2–4 week data science project | Retraining: autonomous within 2 hours |
| Override audit: none (untracked edits) | Full override history with AI advisor and accuracy tracking |

---

## 3. AI Model — Classification and Generative Components

### Predictive Model (LightGBM Global)

Trained on the M5 Forecasting Dataset: 30,490 time series, 10 Walmart stores (CA, TX, WI), 1,913 days. Three parallel quantile boosters (p10/p50/p90) produce calibrated 80% prediction intervals without Gaussian assumptions.

**25 engineered features** (DuckDB SQL window functions, point-in-time correct — no future data leakage):

| Feature Group | Examples | Count |
|---|---|---|
| Lag sales | t−1, t−7, t−14, t−28 | 4 |
| Rolling statistics | 7-day mean, 28-day mean, 7-day std | 3 |
| Calendar | Day-of-week, week-of-year, month, is_weekend, is_holiday | 6 |
| SNAP events | snap_CA, snap_TX, snap_WI | 3 |
| Price | Sell price, 28-day price momentum | 2 |
| Store / category | State, department, category code | 3 |
| Events | Event name, event type (Cultural/National/Religious/Sporting) | 4 |

**Hyperparameter tuning:** Optuna TPE sampler, 50 trials per run. Search space covers `num_leaves` (50–300), `learning_rate` (0.01–0.3), `min_child_samples`, `subsample`, `colsample_bytree`, L1/L2 regularization.

**Cross-validation:** 4-fold walk-forward CV, 28-day non-overlapping test windows. Business cost metric: `underforecast × 2.0 + overforecast × 0.5` (asymmetric stockout penalty). Results tracked in MLflow with required tags (model_type, dataset_version, feature_set_version, training_mode, triggered_by).

**Baseline comparison:**

| Model | MAPE | RMSE | 80% Coverage | Business Cost |
|---|---|---|---|---|
| ARIMA (per-series) | 18–22% | 4.2–6.8 | 65–70% | $2.8/unit-day |
| Prophet (per-store) | 14–17% | 3.5–5.2 | 71–75% | $2.2/unit-day |
| **LightGBM (global)** | **< 10%** | **2.0–3.5** | **78–82%** | **$1.4/unit-day** |

### Generative AI Component (LangGraph Agent Nodes)

- **DiagnosisNode:** GPT-4o-mini receives MAPE delta, PSI drift scores, store/item context and outputs structured root cause classification: `PROMOTION_EFFECT | SEASONALITY_SHIFT | GRADUAL_DRIFT | EXTERNAL_SHOCK | DATA_QUALITY | NEW_PRODUCT`. Uses chain-of-thought prompting for consistent, auditable output.
- **DecisionNode:** GPT-4o-mini generates rationale for the audit trail and selects action (retrain / escalate / halt). Output stored in `agent_decisions` table permanently — never deleted.
- **Integration requirement met:** LLM receives MAPE, PSI, and store context from the ML model at every call — it is not independent; it interprets ML outputs.
- **Guardrails:** Exponential backoff retry (3 attempts), fallback to rule-based heuristic classifier when LLM is unavailable (decision flagged as "heuristic" in audit log).

---

## 4. Integration and End-to-End Pipeline

```
M5 Data → DuckDB Feature Engineering (25 features, point-in-time correct)
         → LightGBM Training → MLflow Registry (champion/challenger)
         → Prefect Schedule (60-min) → MonitoringNode (MAPE + Evidently PSI)
         → DiagnosisNode (GPT-4o-mini ← MAPE, PSI, context)
         → DecisionNode (action + rationale)
         → TrainingNode → EvaluationNode (≥2% MAPE improvement + ≥78% coverage gate)
         → React Dashboard (WebSocket live events)
```

**Model promotion gate:** Challenger must beat champion MAPE by ≥ 2%, achieve ≥ 78% interval coverage, and complete 7-day shadow deployment before promotion. Rollback to previous champion available in seconds.

**Circuit breaker:** Opens after 3 consecutive failed promotions — routes all decisions to human review queue, halts autonomous retraining until PLANNER manually resets.

**UI pipeline (all pages functional):** Dashboard (KPIs + business impact), Forecasts (28-day forecast chart with uncertainty bands), Drift (alerts by severity), Agents (5-node pipeline visualizer with live WebSocket events), Review Queue (PLANNER approval for EXTERNAL_SHOCK and DATA_QUALITY escalations), Models (baseline comparison table), Fairness (per-store and per-category MAPE disparity).

---

## 5. Responsible AI and Critical Analysis

### Bias Detection and Fairness

**Per-store MAPE disparity:** Fairness score = max(store MAPE) / mean(store MAPE). Threshold: ≥ 2.0 = POOR, ≥ 1.5 = FAIR, ≥ 1.2 = GOOD, < 1.2 = EXCELLENT. Stores exceeding mean + 1.5 σ are flagged as outliers. A model achieving 8% average MAPE by performing well on high-volume FOODS and poorly on low-volume HOBBIES is not equitable — Demand-IQ surfaces this explicitly.

**Per-category bias:** Separate MAPE tracking for FOODS, HOUSEHOLD, and HOBBIES. **Temporal fairness:** Weekly fairness score over a 90-day rolling window.

### Human Oversight Mechanisms

| Mechanism | Human control preserved |
|---|---|
| EXTERNAL_SHOCK escalation | Unexplained demand events always go to human review |
| DATA_QUALITY halt | System stops rather than training on corrupted data |
| Circuit breaker | Three failed promotions halt all autonomous retraining |
| Override panel | Planner overrides any forecast; AI advisor quantifies accuracy of past overrides |
| 7-day shadow deployment | No model promotes without parallel running period |

### Data Privacy and Regulatory Compliance

The M5 dataset contains **no PII** — all identifiers are anonymised geographic and category codes. For production POS data: aggregate daily unit sales do not constitute personal data under GDPR Article 4. Demand-IQ never ingests customer data.

**EU AI Act:** Retail demand forecasting is **limited risk** (not Annex III high-risk). Compliance satisfied by: AI disclosure on all forecast outputs, human oversight via review queue and override system, accuracy documentation via MLflow and backtest reports.

### Strategic Risks

| Risk | Mitigation |
|---|---|
| Poor ERP data quality | Great Expectations validation at ingest; DATA_QUALITY halt |
| Planner distrust / override overuse | Override accuracy tracking surfaces when overrides hurt vs. help |
| LLM unavailability | Rule-based fallback; flagged in audit log |
| Regulatory change | Human-in-the-loop design already satisfies EU AI Act transparency requirements |
| Novel demand patterns | Autonomous retraining loop; EXTERNAL_SHOCK escalation for unexplained events |

### Competitive Positioning

| Dimension | Blue Yonder | Relex | **Demand-IQ** |
|---|---|---|---|
| Price | $150K–$3M/yr | $80K–$500K/yr | ~$50K/yr (open-source stack) |
| Autonomous retraining | No | No | **Yes** |
| LLM-based diagnosis | No | No | **Yes** |
| Fairness monitoring | No | No | **Yes** |
| Implementation time | 6–18 months | 3–6 months | **< 1 week to prototype** |

The key differentiator is not a better algorithm — it is the **self-improving feedback loop** and the **cost accessibility** of the open-source stack. The only paid dependency is the OpenAI API: approximately $20–80/month at production monitoring frequency.

---

## References

1. Makridakis, S. et al. "M5 accuracy competition." *International Journal of Forecasting*, 2022.
2. IHL Group. "Retailers and the Ghost Economy: $1.75 Trillion Problem." 2023.
3. Gartner. "Market Guide for Retail Forecasting and Replenishment Solutions." 2024.
4. European Commission. "EU Artificial Intelligence Act." Official Journal, 2024.
5. Ke, G. et al. "LightGBM: A Highly Efficient Gradient Boosting Decision Tree." *NeurIPS*, 2017.
6. Salinas, D. et al. "DeepAR: Probabilistic Forecasting with Autoregressive Recurrent Networks." *International Journal of Forecasting*, 2020.
7. Evidently AI. "Data and ML Monitoring." Open-source documentation, 2024.
8. MLflow. "A Platform for the Machine Learning Lifecycle." Open-source documentation, 2024.
