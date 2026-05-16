# CLAUDE.md — Demand-IQ Project

> This file is the single source of truth for all architectural decisions, conventions, and
> business rules in this project. Claude Code reads this file automatically. Do not deviate
> from the decisions documented here unless a section is explicitly updated.

---

## 1. Project Overview

**Name:** Demand-IQ
**Purpose:** Autonomous demand forecasting and self-improving ML system for retail / supply chain.
**Core capability:** Continuously forecasts product demand across stores and SKUs, detects forecast
degradation, diagnoses root causes, and automatically retrains and promotes better models —
with a human-in-the-loop approval layer for high-risk decisions.

### Business KPIs this system optimises
- Forecast accuracy (MAPE, RMSE, prediction interval coverage)
- Stockout rate reduction
- Overstock / holding cost reduction
- Inventory turnover improvement
- Revenue impact from better replenishment decisions

---

## 2. Full Tech Stack

### Data layer
| Component | Tool | Notes |
|---|---|---|
| Primary data processing | DuckDB | Never use pandas for files > 100k rows |
| Dataframe ops (small) | Polars | Faster than pandas, use only for < 100k row transforms |
| Data lake storage | Apache Parquet + Delta Lake OSS | ACID transactions on local Parquet |
| Batch pipeline | PySpark (local mode) | For full M5 dataset processing |
| Streaming | Apache Kafka (Docker) | Topics: sales_transactions, inventory_updates, external_events |
| Stream processing | Kafka-Python consumer | Simple consumers, not Flink |
| Online feature cache | Redis | Feature store online serving layer |
| Metadata / results DB | PostgreSQL 15 | All structured metadata, audit logs, overrides |

### ML layer
| Component | Tool | Notes |
|---|---|---|
| Baseline model | ARIMA via StatsForecast | Per store-item |
| Primary global model | LightGBM | Trained on all stores/items with lag features |
| Local seasonal model | Prophet | Per store (not per item) |
| Deep learning model | NeuralForecast (TFT / NHITS) | Optional, Phase 3+ |
| Hierarchical reconciliation | StatsForecast MinT | SKU → store → region reconciliation |
| Hyperparameter tuning | Optuna | 50 trials minimum per model |
| Experiment tracking | MLflow (self-hosted) | Every run tagged with model_type, dataset_version, feature_set_version |
| Feature store | Feast OSS | Online (Redis) + offline (Parquet) |
| Data validation | Great Expectations | Run before every training job |

### Agent layer
| Component | Tool | Notes |
|---|---|---|
| Agent framework | LangGraph | Stateful graph, not CrewAI |
| LLM provider | OpenAI API | Model: gpt-4o-mini for cost efficiency; gpt-4o for complex diagnosis |
| Pipeline orchestration | Prefect OSS | Schedule monitoring agent every 60 minutes |
| Drift detection | Evidently AI OSS | PSI threshold: 0.2 |

### Backend
| Component | Tool | Notes |
|---|---|---|
| Framework | FastAPI (Python 3.11) | Async throughout |
| Auth | python-jose + passlib | JWT Bearer tokens, roles: PLANNER, ANALYST |
| Rate limiting | slowapi | Applied to all public endpoints |
| Background tasks | FastAPI BackgroundTasks + Prefect | Short tasks in FastAPI, long jobs in Prefect |
| WebSocket | FastAPI WebSocket | Real-time agent event streaming |
| ORM | SQLAlchemy 2.0 (async) | Alembic for migrations |
| API docs | FastAPI built-in OpenAPI | Auto-generated, always up to date |

### Frontend
| Component | Tool | Notes |
|---|---|---|
| Framework | React 18 + TypeScript + Vite | Strict TypeScript mode |
| Styling | Tailwind CSS v3 | No custom CSS files unless unavoidable |
| Charts | Recharts | All time-series, bar, and area charts |
| State management | Zustand | Global auth state, alert counts |
| Data fetching | React Query (TanStack Query v5) | All API calls go through React Query hooks |
| Routing | React Router v6 | File-based route structure in /pages |
| HTTP client | Axios | Configured instance in /src/lib/axios.ts |
| WebSocket | Native browser WebSocket | Wrapped in custom hook useAgentEvents |
| Icons | Lucide React | No other icon library |
| Forms | React Hook Form + Zod | All forms validated with Zod schema |

### Infrastructure
| Component | Tool | Notes |
|---|---|---|
| Containerisation | Docker + Docker Compose | One compose file brings up entire stack |
| Local database | PostgreSQL 15 (Docker) | Port 5432 |
| Cache | Redis 7 (Docker) | Port 6379 |
| MLflow server | Self-hosted (Docker) | Port 5001, artifact store in /mlflow-artifacts |
| Kafka | Confluent Kafka + Zookeeper (Docker) | Port 9092 |
| Grafana | OSS (Docker) | Port 3001, monitoring dashboards |
| Reverse proxy | Nginx (Docker) | Routes /api → FastAPI, / → React build |

---

## 3. OpenAI API Configuration

```python
# Always use these model assignments — do not change without updating this file
OPENAI_MODELS = {
    "diagnosis": "gpt-4o-mini",       # Root cause classification — cost efficient
    "decision": "gpt-4o-mini",        # Action selection from diagnosis
    "explanation": "gpt-4o",          # Human-readable explanations in review queue
    "embedding": "text-embedding-3-small"  # For similarity-based cold-start
}
```

- API key loaded from environment variable: `OPENAI_API_KEY`
- Never hardcode the API key anywhere in source code
- Use `langchain-openai` as the LangChain integration layer
- Always set `temperature=0` for all agent nodes (deterministic decisions)
- Always set `max_tokens=1000` for diagnosis/decision nodes
- Token usage must be logged to MLflow as a metric on every agent run
- Implement exponential backoff retry (3 attempts) for all OpenAI calls using `tenacity`

---

## 4. Project Folder Structure

```
demand-iq/
│
├── CLAUDE.md                          ← this file
├── README.md
├── Makefile                           ← make up, make down, make backend, make frontend, make test
├── .env.example                       ← all required env vars documented
├── .env                               ← never commit this
├── .gitignore
│
├── backend/
│   ├── main.py                        ← FastAPI app entry point
│   ├── requirements.base.txt          ← core web dependencies
│   ├── requirements.ml.txt            ← ML/data science dependencies
│   ├── alembic/                       ← database migrations
│   │   └── versions/
│   ├── api/
│   │   ├── __init__.py
│   │   ├── deps.py                    ← shared FastAPI dependencies (get_db, get_current_user)
│   │   └── routes/
│   │       ├── forecasts.py
│   │       ├── drift.py
│   │       ├── agents.py
│   │       ├── models.py
│   │       ├── overrides.py
│   │       ├── review_queue.py
│   │       ├── kpis.py
│   │       └── auth.py
│   ├── agents/
│   │   ├── graph.py                   ← LangGraph graph definition
│   │   ├── nodes/
│   │   │   ├── monitoring.py          ← MonitoringNode
│   │   │   ├── diagnosis.py           ← DiagnosisNode
│   │   │   ├── decision.py            ← DecisionNode
│   │   │   ├── training.py            ← TrainingNode
│   │   │   └── evaluation.py          ← EvaluationNode
│   │   ├── safety.py                  ← CircuitBreaker class
│   │   ├── state.py                   ← LangGraph AgentState TypedDict
│   │   └── prompts.py                 ← all OpenAI prompt templates
│   ├── models/
│   │   ├── baseline.py                ← ARIMA via StatsForecast
│   │   ├── lightgbm_global.py         ← LightGBM global model
│   │   ├── prophet_local.py           ← Prophet per-store
│   │   ├── neuralforecast_tft.py      ← TFT (optional Phase 3)
│   │   ├── reconciliation.py          ← Hierarchical MinT reconciliation
│   │   ├── registry.py                ← Champion/challenger + rollback logic
│   │   └── backtesting.py             ← Walk-forward cross-validation
│   ├── pipelines/
│   │   ├── ingest/
│   │   │   ├── m5_loader.py           ← M5 dataset loader via DuckDB
│   │   │   ├── external_signals.py    ← Open-Meteo weather + pytrends
│   │   │   └── kafka_producer.py      ← Simulated streaming producer
│   │   ├── features/
│   │   │   ├── engineering.py         ← All feature transforms (DuckDB SQL)
│   │   │   ├── feature_store.py       ← Feast online/offline serving
│   │   │   └── validation.py          ← Great Expectations checks
│   │   └── prefect_flows.py           ← All Prefect scheduled flows
│   ├── monitoring/
│   │   ├── drift.py                   ← Evidently drift reports
│   │   └── metrics.py                 ← MAPE, RMSE, business cost calculations
│   ├── core/
│   │   ├── config.py                  ← Pydantic Settings, loads from .env
│   │   ├── database.py                ← SQLAlchemy async engine + session
│   │   ├── auth.py                    ← JWT creation + verification
│   │   ├── logging.py                 ← Structured JSON logging
│   │   └── exceptions.py             ← Custom exception classes
│   ├── schemas/
│   │   ├── forecast.py                ← Pydantic request/response schemas
│   │   ├── agent.py
│   │   ├── model.py
│   │   └── user.py
│   └── tests/
│       ├── conftest.py
│       ├── test_pipelines/
│       ├── test_models/
│       ├── test_agents/
│       └── test_api/
│
├── frontend/
│   ├── package.json
│   ├── vite.config.ts
│   ├── tailwind.config.ts
│   ├── tsconfig.json
│   └── src/
│       ├── main.tsx
│       ├── App.tsx
│       ├── lib/
│       │   ├── axios.ts               ← configured Axios instance
│       │   └── queryClient.ts         ← React Query client config
│       ├── store/
│       │   ├── authStore.ts           ← Zustand auth state
│       │   └── alertStore.ts          ← Zustand alert count state
│       ├── hooks/
│       │   ├── useForecasts.ts
│       │   ├── useDrift.ts
│       │   ├── useAgentDecisions.ts
│       │   ├── useAgentEvents.ts      ← WebSocket hook
│       │   ├── useModels.ts
│       │   ├── useReviewQueue.ts
│       │   └── useKPIs.ts
│       ├── components/
│       │   ├── layout/
│       │   │   ├── Sidebar.tsx
│       │   │   └── Header.tsx
│       │   ├── charts/
│       │   │   ├── ForecastChart.tsx   ← Line chart with prediction interval band
│       │   │   ├── AccuracyTrend.tsx
│       │   │   └── DriftChart.tsx
│       │   └── ui/
│       │       ├── Badge.tsx
│       │       ├── KPICard.tsx
│       │       ├── DataTable.tsx
│       │       └── SlideOver.tsx       ← Planner override panel
│       └── pages/
│           ├── Login.tsx
│           ├── Dashboard.tsx
│           ├── Forecasts.tsx
│           ├── Drift.tsx
│           ├── Agents.tsx
│           ├── ReviewQueue.tsx         ← PLANNER role only
│           └── Models.tsx
│
├── data/
│   ├── raw/                           ← original downloaded files, never modified
│   ├── processed/                     ← cleaned Parquet files
│   └── features/                      ← engineered feature Parquet files
│
├── experiments/
│   ├── backtest_results/              ← JSON + HTML backtest reports
│   └── simulations/                   ← drift simulation outputs
│
├── docker/
│   ├── docker-compose.yml
│   ├── nginx.conf
│   └── mlflow/
│       └── Dockerfile
│
├── docs/
│   ├── postman_collection.json        ← generated after Phase 5
│   └── architecture.md
│
└── mlflow-artifacts/                  ← MLflow artifact store (gitignored)
```

---

## 5. Database Schema

### PostgreSQL tables (managed by Alembic migrations)

```sql
-- Users and auth
CREATE TABLE users (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    email VARCHAR(255) UNIQUE NOT NULL,
    hashed_password VARCHAR(255) NOT NULL,
    role VARCHAR(20) NOT NULL CHECK (role IN ('PLANNER', 'ANALYST')),
    is_active BOOLEAN DEFAULT TRUE,
    created_at TIMESTAMPTZ DEFAULT NOW()
);

-- Agent decision audit log (NEVER delete rows from this table)
CREATE TABLE agent_decisions (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    timestamp TIMESTAMPTZ DEFAULT NOW(),
    node VARCHAR(50) NOT NULL,           -- MonitoringNode, DiagnosisNode, etc.
    input_context JSONB NOT NULL,        -- full context passed to node
    decision VARCHAR(100) NOT NULL,      -- action taken or recommended
    rationale TEXT,                      -- OpenAI explanation
    root_cause VARCHAR(50),              -- PROMOTION_EFFECT | SEASONALITY_SHIFT | etc.
    outcome VARCHAR(50),                 -- APPROVED | REJECTED | PENDING | COMPLETED
    mape_before FLOAT,
    mape_after FLOAT,
    openai_tokens_used INTEGER,
    run_id VARCHAR(100)                  -- MLflow run ID if retraining triggered
);

-- Human review queue
CREATE TABLE human_review_queue (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    created_at TIMESTAMPTZ DEFAULT NOW(),
    alert_type VARCHAR(50) NOT NULL,
    agent_recommendation TEXT NOT NULL,
    context JSONB NOT NULL,
    status VARCHAR(20) DEFAULT 'PENDING' CHECK (status IN ('PENDING','APPROVED','REJECTED')),
    reviewed_by UUID REFERENCES users(id),
    reviewed_at TIMESTAMPTZ,
    reviewer_notes TEXT,
    decision_id UUID REFERENCES agent_decisions(id)
);

-- Planner forecast overrides
CREATE TABLE forecast_overrides (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    created_at TIMESTAMPTZ DEFAULT NOW(),
    item_id VARCHAR(50) NOT NULL,
    store_id VARCHAR(20) NOT NULL,
    override_date DATE NOT NULL,
    model_forecast FLOAT NOT NULL,
    override_value FLOAT NOT NULL,
    reason VARCHAR(50) NOT NULL,         -- PROMO_NOT_IN_DATA | LOCAL_KNOWLEDGE | SUPPLY_CONSTRAINT | OTHER
    notes TEXT,
    created_by UUID REFERENCES users(id),
    actual_value FLOAT,                  -- filled in after the date passes
    override_mape FLOAT,                 -- computed retrospectively
    model_mape FLOAT                     -- computed retrospectively
);

-- Circuit breaker state
CREATE TABLE circuit_breaker_state (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    updated_at TIMESTAMPTZ DEFAULT NOW(),
    consecutive_failures INTEGER DEFAULT 0,
    is_open BOOLEAN DEFAULT FALSE,       -- TRUE = autonomous retraining halted
    last_failure_reason TEXT
);

-- Drift alerts
CREATE TABLE drift_alerts (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    created_at TIMESTAMPTZ DEFAULT NOW(),
    store_id VARCHAR(20),
    item_id VARCHAR(50),
    drift_type VARCHAR(30) NOT NULL,     -- DATA_DRIFT | CONCEPT_DRIFT | SEASONALITY_DRIFT
    psi_score FLOAT,
    severity VARCHAR(10) CHECK (severity IN ('LOW','MEDIUM','HIGH')),
    resolved BOOLEAN DEFAULT FALSE,
    resolved_at TIMESTAMPTZ,
    agent_decision_id UUID REFERENCES agent_decisions(id)
);
```

---

## 6. API Contract

### Base URL
- Development: `http://localhost:8000`
- All endpoints prefixed: `/api/v1/`
- WebSocket: `ws://localhost:8000/ws/agent-events`

### Auth
- JWT Bearer token in Authorization header
- Token expiry: 24 hours
- Roles: `PLANNER` (read + write + approve), `ANALYST` (read only)

### Standard forecast response schema
```json
{
  "item_id": "FOODS_1_001_CA_1",
  "store_id": "CA_1",
  "forecasts": [
    {
      "date": "2024-01-15",
      "forecast": 42.5,
      "lower_80": 31.2,
      "upper_80": 53.8,
      "model": "lightgbm_global",
      "is_override": false
    }
  ]
}
```

### All endpoints
| Method | Path | Auth | Description |
|---|---|---|---|
| POST | /api/v1/auth/login | Public | Returns JWT token |
| GET | /api/v1/forecasts | ANALYST+ | Query by store_id, item_id, horizon |
| GET | /api/v1/forecasts/accuracy | ANALYST+ | MAPE/RMSE/bias by store or item |
| GET | /api/v1/drift/alerts | ANALYST+ | Active drift alerts with severity |
| GET | /api/v1/drift/report/{store_id} | ANALYST+ | Evidently HTML report URL |
| GET | /api/v1/agents/decisions | ANALYST+ | Audit log, paginated |
| GET | /api/v1/models/registry | ANALYST+ | All models, champion flagged |
| POST | /api/v1/models/{name}/rollback | PLANNER | Roll back to previous champion |
| GET | /api/v1/review-queue | PLANNER | Pending approval items |
| POST | /api/v1/review-queue/{id}/approve | PLANNER | Approve with notes |
| POST | /api/v1/review-queue/{id}/reject | PLANNER | Reject with notes |
| POST | /api/v1/overrides | PLANNER | Submit manual forecast override |
| GET | /api/v1/kpis | ANALYST+ | Business KPIs for a time period |
| WS | /ws/agent-events | ANALYST+ | Real-time agent event stream |

### WebSocket event schema
```json
{
  "event_type": "DRIFT_DETECTED | DIAGNOSIS_COMPLETE | RETRAINING_STARTED | MODEL_PROMOTED | HUMAN_REVIEW_REQUIRED | CIRCUIT_BREAKER_OPEN",
  "timestamp": "2024-01-15T10:30:00Z",
  "severity": "INFO | WARNING | CRITICAL",
  "message": "Human-readable description",
  "payload": {}
}
```

---

## 7. Agent Architecture

### LangGraph node definitions

```
MonitoringNode → DiagnosisNode → DecisionNode → TrainingNode → EvaluationNode
                                      ↓
                              HumanReviewQueue (if EXTERNAL_SHOCK or CircuitBreaker open)
```

### Root cause taxonomy (DiagnosisNode output)
| Root cause | Description | Decision action |
|---|---|---|
| `PROMOTION_EFFECT` | Promo not captured in features | Add promo feature + retrain |
| `SEASONALITY_SHIFT` | Pattern changed vs last year | Rolling window retrain |
| `GRADUAL_DRIFT` | Slow distribution shift | Incremental update |
| `EXTERNAL_SHOCK` | Sudden unexplained spike/drop | Flag for human review |
| `DATA_QUALITY` | Missing/corrupt input data | Halt + alert, do not retrain |
| `NEW_PRODUCT` | Cold-start item with no history | Use embedding similarity model |

### Circuit breaker rules
- Opens after 3 consecutive autonomous retrains that fail to improve MAPE
- When open: all decisions go to `human_review_queue`, no autonomous retraining
- Reset: manual only, via PLANNER role API call `POST /api/v1/agents/circuit-breaker/reset`

### Model promotion rules
- Challenger must beat champion MAPE by ≥ 2%
- Challenger must beat champion business cost metric by ≥ 1%
- Prediction interval coverage must be ≥ 78% (80% intervals should cover 78–82% of actuals)
- Shadow deployment minimum: 7 days of parallel running before promotion
- Rollback always available to previous champion

---

## 8. ML Conventions

### Feature engineering rules
- All feature transforms written in DuckDB SQL (not Python loops)
- Point-in-time correctness: no future data leakage — features at time T use only data from T-1 and earlier
- Lag features required: t-1, t-7, t-14, t-28
- Rolling features required: 7d mean, 28d mean, 7d std — per item-store pair
- All features saved to `/data/features/m5_features.parquet`
- Feature schema must be versioned — any change increments `feature_set_version` tag in MLflow

### Standard model output schema
Every model class must implement `predict()` returning this schema:
```python
{
    "item_id": str,
    "store_id": str,
    "date": date,
    "forecast": float,
    "lower_80": float,   # 10th percentile
    "upper_80": float,   # 90th percentile
    "model_name": str,
    "model_version": str
}
```

### Backtesting convention
- Walk-forward cross-validation: 4 folds, 28 days each
- No overlap between train and test windows
- Metrics computed per fold and averaged: MAPE, RMSE, interval coverage
- Business cost = `underforecast_units * 2.0 + overforecast_units * 0.5`
- Results saved to `/experiments/backtest_results/{model_name}_{timestamp}.json`

### MLflow tagging (required on every run)
```python
mlflow.set_tags({
    "model_type": "lightgbm_global",       # model class name
    "dataset_version": "m5_v1",            # dataset snapshot identifier
    "feature_set_version": "v2",           # feature pipeline version
    "training_mode": "full | incremental | shadow",
    "triggered_by": "scheduled | drift_alert | manual"
})
```

---

## 9. Dataset Reference

### M5 Forecasting Dataset (primary)
- Source: Kaggle — Walmart M5 Forecasting Accuracy competition
- Files: `sales_train_evaluation.csv`, `calendar.csv`, `sell_prices.csv`
- Download to: `/data/raw/m5/`
- Scale: 30,490 series, 1,913 days, 10 stores across 3 states (CA, TX, WI)
- Store IDs: CA_1, CA_2, CA_3, CA_4, TX_1, TX_2, TX_3, WI_1, WI_2, WI_3
- Categories: HOBBIES, HOUSEHOLD, FOODS (3 departments, 7 categories, 3,049 items)

### Rossmann Store Sales (secondary — promotion modeling)
- Source: Kaggle — Rossmann Store Sales competition
- Download to: `/data/raw/rossmann/`
- Use for: enriching promotion feature engineering patterns

### External signal sources (free, no API key unless noted)
| Signal | Source | Python library |
|---|---|---|
| Weather (historical + forecast) | Open-Meteo | `openmeteo-requests` |
| Search trends | Google Trends | `pytrends` |
| US public holidays | Python library | `holidays` |

---

## 10. Environment Variables

All variables defined in `.env` (never committed). Template in `.env.example`:

```bash
# Application
APP_ENV=development
SECRET_KEY=your-secret-key-min-32-chars
ACCESS_TOKEN_EXPIRE_MINUTES=1440

# OpenAI
OPENAI_API_KEY=sk-...
OPENAI_ORG_ID=org-...              # optional

# Database
POSTGRES_HOST=localhost
POSTGRES_PORT=5432
POSTGRES_DB=demandiq
POSTGRES_USER=demandiq
POSTGRES_PASSWORD=changeme

# Redis
REDIS_HOST=localhost
REDIS_PORT=6379
REDIS_PASSWORD=

# Kafka
KAFKA_BOOTSTRAP_SERVERS=localhost:9092
KAFKA_TOPIC_SALES=sales_transactions
KAFKA_TOPIC_INVENTORY=inventory_updates
KAFKA_TOPIC_EVENTS=external_events

# MLflow
MLFLOW_TRACKING_URI=http://localhost:5001
MLFLOW_EXPERIMENT_NAME=demand-iq

# Feast feature store
FEAST_REPO_PATH=./backend/feature_repo

# Frontend (Vite)
VITE_API_BASE_URL=http://localhost:8000
VITE_WS_BASE_URL=ws://localhost:8000
```

---

## 11. Docker Services

All services started with `make up` or `docker-compose up -d`:

| Service | Image | Port | Purpose |
|---|---|---|---|
| `postgres` | postgres:15 | 5432 | Primary database |
| `redis` | redis:7-alpine | 6379 | Feature cache + session store |
| `zookeeper` | confluentinc/cp-zookeeper:7.5 | 2181 | Kafka dependency |
| `kafka` | confluentinc/cp-kafka:7.5 | 9092 | Streaming broker |
| `mlflow` | custom (./docker/mlflow) | 5001 | Experiment tracking UI |
| `grafana` | grafana/grafana:10-oss | 3001 | Operational monitoring |
| `nginx` | nginx:alpine | 80 | Reverse proxy |

Backend and frontend run locally (not in Docker) during development for hot-reload.

---

## 12. Code Quality Standards

### Python
- Formatter: Black (`line-length = 88`)
- Linter: Ruff
- Type hints: required on all function signatures
- Docstrings: required on all classes and public functions (Google style)
- No `pandas` for files > 100k rows — use DuckDB
- All async database calls use `async with AsyncSession` pattern
- Never use `SELECT *` in production queries — always name columns

### TypeScript / React
- Strict TypeScript mode enabled
- No `any` types — use `unknown` + type guards if needed
- All API response types defined in `/src/types/api.ts`
- React Query hooks live in `/src/hooks/` — no inline `useQuery` in components
- Components are functional only — no class components
- No inline styles — Tailwind classes only

### Testing
- Python: pytest with `pytest-asyncio` for async tests
- Minimum coverage target: 70% on `/backend/models/` and `/backend/agents/`
- Frontend: Vitest + React Testing Library for critical components
- Every PR must pass: `make test` (runs pytest + vitest)

---

## 13. Build Commands (Makefile)

```makefile
make up          # docker-compose up -d (all background services)
make down        # docker-compose down
make backend     # uvicorn backend.main:app --reload --port 8000
make frontend    # cd frontend && npm run dev
make migrate     # alembic upgrade head
make test        # pytest backend/tests/ + vitest run
make lint        # ruff check backend/ + tsc --noEmit
make ingest      # python -m pipelines.ingest --dataset m5
make train       # python -m models.train --model lightgbm
make backtest    # python -m models.backtest --model lightgbm
make simulate    # python -m experiments.simulate_drift
```

---

## 14. Development Phases

| Phase | Scope | Status |
|---|---|---|
| 1 | Project scaffold, Docker environment, CI skeleton | DONE |
| 2 | Data pipeline — M5 ingestion, feature engineering, feature store | IN PROGRESS |
| 3 | Forecasting models — LightGBM, Prophet, backtesting, MLflow registry | IN PROGRESS |
| 4 | Agent layer — LangGraph graph, OpenAI integration, circuit breaker | DONE |
| 5 | FastAPI backend — all REST + WebSocket endpoints, JWT auth | DONE |
| 6 | React frontend — dashboard, forecast view, agent feed, planner workbench | DONE |

### Phase Notes

**Phase 1 — DONE**
- Docker Compose (postgres, redis, kafka, mlflow, grafana, nginx), Makefile, Nginx config, MLflow Dockerfile all present.

**Phase 2 — IN PROGRESS**
- Pipeline code complete: `m5_loader.py`, `engineering.py`, `feature_store.py`, `validation.py`, `kafka_producer.py`, `external_signals.py`, `prefect_flows.py`.
- Synthetic demo seeds running (10 stores x 50 items, 59k rows across 5 tables via `seeds/demo_data.py`).
- **Pending:** Download real M5 CSV files from Kaggle to `/data/raw/m5/`, run `make ingest`, populate Feast feature store (`feature_repo/` directory missing), validate Great Expectations checks end-to-end.

**Phase 3 — IN PROGRESS**
- Model code complete: `lightgbm_global.py`, `prophet_local.py`, `baseline.py` (ARIMA), `reconciliation.py`, `backtesting.py`, `registry.py`, `train.py`, `mlflow_utils.py`.
- Prophet installed in venv; synthetic champion row seeded in `model_registry`.
- **Pending:** Run `make train` after real M5 data ingested, generate actual trained artifacts, log real MLflow runs with required tags, run `make backtest`, populate `experiments/backtest_results/`.

**Phase 4 — DONE**
- LangGraph graph with 5 nodes (monitoring, diagnosis, decision, training, evaluation), circuit breaker (`safety.py`), agent state, all prompts.
- AI Override Advisor (`POST /api/v1/overrides/advisor`) — GPT-4o-mini lifts analysis + HIGH/MEDIUM/LOW confidence.
- Forecast Narrative SSE (`POST /api/v1/forecasts/narrative`) — streaming GPT-4o-mini interpretation.

**Phase 5 — DONE**
- 11 route files: agents, auth, chat, drift, fairness, forecasts, kpis, models, overrides, review_queue.
- JWT auth (`core/auth.py`), rate limiting (`api/limiter.py`), WebSocket (`core/websocket.py`).
- 4 Alembic migrations applied (001 initial, 002 model tables, 003 core tables, 004 daily_sales).
- Extra endpoints beyond spec: `/overrides/advisor`, `/overrides/retrain-signals`, `/forecasts/actuals`, `/forecasts/narrative`.

**Phase 6 — DONE**
- 10 pages: Landing, Login, Dashboard, Forecasts, Drift, Agents, Models, ReviewQueue, Chat, Fairness.
- Full component library: ForecastChart, AccuracyTrend, DriftChart, Header, Sidebar, Badge, DataTable, KPICard, SlideOver, FloatingChat, AgentPipelineView.
- 10 React Query hooks covering all data domains.
- Override panel with AI advisor UI (confidence badge, historical stats, streaming recommendation).

---

## 15. Pending Work

Items not yet addressed; ordered by priority:

### High Priority
- [ ] **Real M5 data ingestion** — download `sales_train_evaluation.csv`, `calendar.csv`, `sell_prices.csv` from Kaggle to `/data/raw/m5/`, then run `make ingest` to populate DuckDB + Parquet features
- [ ] **Train real models** — run `make train --model lightgbm` + `make train --model prophet` after ingestion; log to MLflow with required tags (`model_type`, `dataset_version`, `feature_set_version`, `training_mode`, `triggered_by`)
- [ ] **Feast feature store setup** — create `backend/feature_repo/` directory and define feature views for online/offline serving

### Medium Priority
- [ ] **Expand test coverage** — currently only 3 test files (`test_health.py`, `test_safety.py`, `test_metrics.py`); target 70% coverage on `backend/models/` and `backend/agents/` per coding standards
- [ ] **Great Expectations validation** — wire up `pipelines/features/validation.py` to actually run GE checkpoint before training jobs
- [ ] **Backtest reports** — run `make backtest` and confirm HTML + JSON artifacts written to `experiments/backtest_results/`
- [ ] **`.env.example` at root** — currently only `backend/.env` exists; add a root-level `.env.example` for onboarding

### Lower Priority
- [ ] **Kafka live streaming** — `kafka_producer.py` simulates events; connect to real Kafka topic and validate consumer end-to-end
- [ ] **Grafana dashboards** — Docker service defined but dashboards not provisioned; add provisioning JSON for MAPE trend, drift alert count, agent decision latency
- [ ] **Shadow deployment enforcement** — `registry.py` has promotion logic; confirm 7-day shadow deployment gate is enforced before any champion swap
- [ ] **Frontend tests** — no Vitest tests present; add tests for critical components (ForecastChart, override panel submit flow)

Update status to `IN PROGRESS` or `DONE` as you complete each phase.

---

## 15. Important Constraints

- Never commit `.env` — it is in `.gitignore`
- Never commit `/data/raw/` — files are too large, document download steps in README
- Never delete rows from `agent_decisions` table — it is a permanent audit log
- Never promote a model without shadow deployment (minimum 7 days)
- Never call OpenAI API without logging token usage to MLflow
- Never run feature engineering without point-in-time correctness validation
- The circuit breaker state must be checked at the start of every MonitoringNode run
- All agent prompt templates live in `backend/agents/prompts.py` — not inline in node files