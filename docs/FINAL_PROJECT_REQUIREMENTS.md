# Demand-IQ — Final Project Requirements & Gap Analysis
> Last updated: 2026-05-09  
> Purpose: Single source of truth for what this project must deliver for a 100/100 score.

---

## Grading Rubric (100 Points Total — 50% of Final Grade)

| Section | Points | What Earns Full Credit |
|---|---|---|
| Presentation & Research | 20 | Business sector analysis, "Who/Why/How" framework, AI transformation assessment |
| Landing Page & Business Product | 20 | Public-facing page with value prop, working AI demo, business-user output display |
| AI Model (Classification or Generative) | 20 | Real trained model, evaluation metrics tied to business impact |
| Integration & End-to-End | 20 | Working UI + model pipeline, classification output feeding generative system |
| Responsible AI & Critical Analysis | 20 | Bias detection, fairness mitigation, ethical considerations, failure scenarios |

---

## What the Rubric Actually Requires (Expanded)

### 1. Presentation & Research (20 pts)

**Business sector analysis:**
- Identify real market with paying customers (retail demand forecasting → $X billion market)
- Quantify pain point (stockouts cost retail $1.7T globally per year; overstock = working capital waste)
- Analyze how AI has already transformed — or can transform — this industry
- Examine barriers to adoption

**WHO framework:**
- Key stakeholders affected by AI in this sector
- Who benefits most (demand planners, supply chain managers, CFOs)
- Who faces displacement (manual forecasters, spreadsheet analysts)
- Who is leading adoption today (Oracle, SAP, Blue Yonder)
- Primary target customer: **mid-market retailers with 10–200 SKUs per store, no dedicated data science team**

**WHY framework:**
- Why AI suits this problem (high-dimensional, seasonality, volatile demand)
- Why current solutions fall short (Excel/legacy ERP = no continuous learning)
- Why now (cloud ML, LangGraph, affordable LLM APIs)
- Why certain segments resist (data silos, IT integration complexity)

**HOW framework:**
- How the AI creates measurable value (MAPE reduction → stockout reduction → revenue)
- How it's implemented (LangGraph agent pipeline, LightGBM, OpenAI)
- How business processes change (planners move from building forecasts to reviewing AI recommendations)
- How success is measured (MAPE < 10%, stockout rate reduction, override accuracy tracking)

**Deliverable:** Research Report document + slide deck

---

### 2. Landing Page & Business Product (20 pts)

**Public-facing landing page must include:**
- Hero: Business problem + value proposition in plain language
- Target customer description (who this is for)
- Key features (3–5 with business outcomes, not technical names)
- How it works (simple 3-step flow — not technical architecture)
- Business metrics / outcomes (what a customer achieves)
- Call to action (demo login or "Request access")

**Working AI product must:**
- Allow real interaction (login, view forecasts, see agent decisions)
- Display model output in business terms (not just numbers — show impact, status, recommendation)
- Have a performance/metrics page showing model evaluation results

---

### 3. AI Model (20 pts)

**Classification component (demand forecasting = regression/prediction):**
- Trained on real data (M5 Forecasting Dataset)
- Algorithm justified (LightGBM global model — why vs ARIMA, why vs Prophet)
- Feature engineering documented (25 features: lags, rolling stats, calendar, prices, SNAP)
- Hyperparameter tuning (Optuna, 50 trials, TPE sampler)
- Cross-validation (4-fold walk-forward CV, 28-day folds)
- **Required metrics:** MAPE, RMSE, interval coverage — tied to business impact
- **Baseline comparison:** LightGBM vs ARIMA vs Prophet — show improvement
- Training process documented

**Generative AI component:**
- DiagnosisNode: gpt-4o-mini classifies root cause (PROMOTION_EFFECT, SEASONALITY_SHIFT, etc.)
- DecisionNode: gpt-4o-mini generates rationale for audit trail
- Prompt engineering with chain-of-thought + business context
- Output evaluation: are classifications accurate? is rationale useful?
- Guardrails: retry logic, fallback heuristics, content filtering
- **Integration requirement:** LLM receives MAPE, PSI, store context from ML model — NOT independent

---

### 4. Integration & End-to-End (20 pts)

**Pipeline flow (must be demonstrable):**
```
M5 Data → Feature Engineering (DuckDB) → LightGBM Training → MLflow Registry
                                                    ↓
    Prefect Schedule (hourly) → MonitoringNode (MAPE + PSI check)
                                        ↓
                              DiagnosisNode (LLM ← MAPE, PSI, context)
                                        ↓
                              DecisionNode (LLM rationale + rule action)
                                        ↓
                    TrainingNode ←→ EvaluationNode → Champion Promotion
                                        ↓
                              React Dashboard (WebSocket live events)
```

**UI requirements:**
- All pages functional with real API calls
- Agent pipeline visualizer showing live node activity
- Review queue for human-in-the-loop approval

---

### 5. Responsible AI & Critical Analysis (20 pts)

**Bias detection — MUST implement:**
- Check for per-store MAPE disparity (does model perform worse on certain stores?)
- Check for per-category bias (HOBBIES vs HOUSEHOLD vs FOODS)
- Check for temporal bias (does the model degrade for certain time periods?)
- Population Stability Index already used for drift — extend to fairness monitoring

**Fairness mitigation:**
- Equal representation in training data (all stores, all categories)
- Separate MAPE reporting by store group / category
- Alert when one store group's MAPE is >X% worse than mean

**Ethical considerations to document:**
- Data privacy (no PII in M5 dataset — state this explicitly)
- Transparency (every decision has an audit trail in agent_decisions table)
- Human oversight (circuit breaker + review queue — humans always have final say)
- Model failure scenarios (what happens if LLM is unavailable, if data quality fails)
- Competitive displacement risk (addressed via human-in-the-loop, planner role preserved)

**Critical analysis sections:**
- Business opportunities (TAM, use cases, competitive landscape)
- Business strategy (adoption path, change management, ROI)
- Regulatory challenges (GDPR for retail data, EU AI Act compliance)
- Model performance optimization (how metrics tie to revenue)
- Implementation risks and mitigations

---

## Current Project Status vs Requirements

### Score Estimate by Section

| Section | Max | Current Estimate | Gap |
|---|---|---|---|
| Presentation & Research | 20 | 10 | Research report not written; WHO/WHY/HOW not formalized |
| Landing Page | 20 | 5 | No public landing page exists |
| AI Model | 20 | 16 | Models implemented, metrics tracked; needs baseline comparison display |
| Integration & End-to-End | 20 | 16 | Pipeline functional; minor gaps in data availability |
| Responsible AI | 20 | 3 | Bias detection completely missing; ethics not documented in product |
| **TOTAL** | **100** | **~50** | **~50 points to close** |

---

## Gap Analysis: What Must Be Built

### CRITICAL (blocks significant scoring)

#### GAP 1 — Public Landing Page [blocks 15+ pts]
**Missing:** No public-facing page. Project starts at `/login`.  
**Must build:**
- `frontend/src/pages/Landing.tsx` — full marketing page
- Route in App.tsx as default `/` (unauthenticated)
- Sections: Hero, Problem, Solution, Features, How It Works, Metrics/Results, CTA
- Include demo credentials so graders can log in
- Add a "View Live Demo" or "See Results" link to the model performance section

#### GAP 2 — Bias Detection & Fairness Page [blocks 15+ pts]
**Missing:** Zero bias/fairness code.  
**Must build:**
- `backend/monitoring/fairness.py` — compute per-store and per-category MAPE disparity
- `backend/api/routes/fairness.py` — expose fairness metrics via API
- `frontend/src/pages/Fairness.tsx` — dedicated page showing:
  - Per-store MAPE distribution (bar chart, highlight outliers)
  - Per-category MAPE comparison (HOBBIES vs HOUSEHOLD vs FOODS)
  - Fairness score (max MAPE / mean MAPE — lower = more fair)
  - Historical fairness trend
- Add to sidebar navigation

#### GAP 3 — Research Report & WHO/WHY/HOW Documentation [blocks 10+ pts]
**Missing:** No formal research document.  
**Must write:** `docs/RESEARCH_REPORT.md` covering:
- Business sector: $X billion retail inventory optimization market
- WHO: target customer, stakeholders, who benefits, who faces displacement
- WHY: why AI, why now, why this approach
- HOW: implementation, metrics, business process change
- Competitive analysis (Blue Yonder, Oracle, SAP vs Demand-IQ)
- Regulatory considerations (EU AI Act, GDPR)
- Strategic risks and mitigations

#### GAP 4 — Model Performance Page (Explicit Evaluation Display) [blocks 5+ pts]
**Partially done:** Models.tsx shows champion metrics. Need explicit evaluation page.  
**Must add:**
- Baseline comparison table: LightGBM vs ARIMA vs Prophet (MAPE, RMSE, coverage)
- Training curve / backtesting results visualization
- Business impact translation (MAPE reduction → estimated stockout cost reduction)
- Add to the Models page or create `frontend/src/pages/ModelEvaluation.tsx`

---

### IMPORTANT (improves existing scoring)

#### GAP 5 — Ethical Considerations in Product UI
**Add to existing pages:**
- Disclaimer/transparency section in Agent Activity page (explain what the AI decides autonomously vs what requires human approval)
- Data source attribution on Forecasts page
- "Why this recommendation?" expandable section in ReviewQueue

#### GAP 6 — Business Metrics Translation
**Dashboard currently shows:** Technical metrics (MAPE %)  
**Must also show:** Business impact estimates
- "MAPE improvement of X% → estimated Y fewer stockouts per week"
- "Override accuracy: planners beat the model X% of the time"
- Revenue/cost impact framing (even if estimated)

#### GAP 7 — Guardrails Documentation in UI
**Currently:** Content filter exists in code (backend/services/content_filter.py — wait, this is AlphaDeck not Demand-IQ)  
**For Demand-IQ:** Document and show:
- What happens when LLM is unavailable (fallback heuristic)
- Circuit breaker behavior shown explicitly
- Human review routing shown explicitly

---

## Deliverables Checklist

> Last verified: 2026-05-10

| Deliverable | Status | Notes |
|---|---|---|
| **Landing Page** (`frontend/src/pages/Landing.tsx`) | ✅ Done | Full marketing page — hero, features, metrics, CTA, demo credentials |
| **Fairness / Bias Page** (`frontend/src/pages/Fairness.tsx`) | ✅ Done | Bar/line charts, per-store & per-category MAPE, fairness score, outlier flagging |
| **Fairness API** (`backend/api/routes/fairness.py`) | ✅ Done | Per-store, per-category, temporal trend + overall rating endpoint |
| **Model Evaluation Display** (Models.tsx) | ✅ Done | Baseline comparison table (LightGBM vs ARIMA vs Prophet), business impact metrics |
| **All existing pages functional** | ✅ Done | — |
| **Agent pipeline (5 nodes)** | ✅ Done | — |
| **ML models (LightGBM, ARIMA, Prophet)** | ✅ Done | — |
| **Business Impact KPIs** (Dashboard.tsx) | ✅ Done | Working capital release, AI autonomy rate, planner hours recovered — all derived from existing API |
| **Ethical AI panel** (Agents.tsx + ReviewQueue.tsx) | ✅ Done | Transparency panel (autonomy/human-required/guardrails) + per-alert escalation explainer in SlideOver |
| **Research Report** (`docs/RESEARCH_REPORT.md`) | ✅ Done | WHO/WHY/HOW, competitive analysis, regulatory, failure scenarios, business metrics |
| **Slide Deck** (`docs/SLIDE_DECK.md`) | ✅ Done | 16 content slides + 3 appendix slides covering all 5 rubric sections |
| **Recorded presentation (10 min)** | ❌ Not started | Record demo walkthrough |

---

## Remaining Build Order

Items still requiring work, ordered by rubric impact:

```
Priority 1 — Dashboard business impact (⚠️ Partial)
  2. Dashboard.tsx — add 2-3 business impact KPI cards below MAPE tiles:
     "Estimated stockout reduction this period", "Planner override accuracy",
     "Avg time to retraining" — framed in business, not technical language

Priority 3 — Presentation
  3. Record 10-min presentation walkthrough
     Script: Landing → Forecasts → override demo → Agents live events
     → Fairness page → circuit breaker → close with business impact numbers
```

---

## Key Business Metrics to Highlight

| Metric | Value | Business Meaning |
|---|---|---|
| Target MAPE | < 10% | Considered excellent for retail forecasting |
| Baseline ARIMA MAPE | ~18–22% | Industry baseline without ML |
| LightGBM MAPE | < 10% | Our model target |
| MAPE improvement | ~50% relative | Translates to fewer stockouts |
| Prediction interval coverage | ≥ 78% | 80% intervals covering 78–82% of actuals |
| Retraining cycle | 60 minutes | Fastest autonomous retraining loop in class |
| Human review routing | EXTERNAL_SHOCK + DATA_QUALITY | High-risk decisions always go to human |
| Circuit breaker | Opens after 3 failures | Prevents model degradation loops |

---

## Framing for Investors / Judges

> **Problem:** Retail stockouts cost the industry $1.7 trillion annually. Manual demand planning is slow, siloed, and can't adapt to real-time signal shifts.

> **Solution:** Demand-IQ is an autonomous AI system that forecasts demand, detects forecast degradation in real time, diagnoses the root cause using GPT-4o-mini, and retrains its own model — without human intervention — while keeping planners in control of high-risk decisions.

> **Defensibility:** The system learns from its own failures. Every wrong forecast is an input to the next training cycle. Competitors using static models can't match this flywheel.

> **Market:** $X billion global supply chain analytics market. Target: mid-market retailers ($10M–$500M revenue) who lack data science teams but need ML-grade forecasting.

---

## Notes for Presentation

- Lead with the business problem, not the technology
- Show the pipeline running live (Agents page → live WebSocket events)
- Show a forecast override and explain why planners retain control
- Show the circuit breaker — explain why this is critical for trust
- End with the fairness page — show the model treats all stores equally
- Tie every feature back to a business metric (stockout reduction, cost savings, planner time saved)
