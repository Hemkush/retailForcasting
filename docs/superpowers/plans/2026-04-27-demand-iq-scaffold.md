# Demand-IQ Monorepo Scaffold Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Create a complete working-stub monorepo scaffold for Demand-IQ so that `uvicorn backend.main:app` and `npm run dev` both start without errors on day one.

**Architecture:** Hybrid Docker (infra-only: postgres, redis, kafka, zookeeper, mlflow, grafana); FastAPI backend and React/Vite frontend run locally for fast hot-reload on Windows. Every file is syntactically valid with correct imports, class/function skeletons, and `# TODO` markers — no business logic yet.

**Tech Stack:** FastAPI 0.111 · Python 3.11 · SQLAlchemy 2 async · LangGraph · LangChain-OpenAI · React 18 · TypeScript strict · Vite 5 · Tailwind CSS 3 · Recharts · Zustand · TanStack Query v5 · React Router v6 · Docker Compose

---

## File Map

### Root
| Path | Responsibility |
|---|---|
| `Makefile` | 10 dev targets (`up`, `down`, `backend`, `frontend`, `migrate`, `test`, `lint`, `ingest`, `train`, `simulate`) |
| `.env.example` | All 17 required env vars with placeholder values |
| `.gitignore` | Excludes .env, data/raw/, mlflow-artifacts/, __pycache__, node_modules, dist |
| `README.md` | Prerequisites, Quick Start (4 steps), Running Dev Servers, Env Vars, Project Structure |

### data/ & experiments/
| Path | Responsibility |
|---|---|
| `data/raw/.gitkeep` | Placeholder — raw M5 CSV files go here (gitignored) |
| `data/processed/.gitkeep` | Cleaned Parquet outputs |
| `data/features/.gitkeep` | Engineered feature Parquets |
| `experiments/backtest_results/.gitkeep` | JSON+HTML backtest reports |
| `experiments/simulations/.gitkeep` | Drift simulation outputs |

### Docker
| Path | Responsibility |
|---|---|
| `docker/docker-compose.yml` | 6 services: postgres, redis, zookeeper, kafka, mlflow, grafana |
| `docker/nginx.conf` | /api → FastAPI, / → React static |
| `docker/mlflow/Dockerfile` | python:3.11-slim + mlflow + psycopg2-binary |

### Backend core
| Path | Responsibility |
|---|---|
| `backend/core/config.py` | Pydantic BaseSettings, loads all .env vars |
| `backend/core/database.py` | Async SQLAlchemy engine + session + Base |
| `backend/core/auth.py` | JWT create/verify, bcrypt password hashing |
| `backend/core/logging.py` | Structured JSON logger |
| `backend/core/exceptions.py` | Custom HTTPException subclasses |

### Backend schemas
| Path | Responsibility |
|---|---|
| `backend/schemas/user.py` | UserCreate, UserRead, Token Pydantic models |
| `backend/schemas/forecast.py` | ForecastPoint, ForecastResponse, AccuracyResponse |
| `backend/schemas/agent.py` | AgentDecisionRead, ReviewQueueItem, ReviewQueueAction |
| `backend/schemas/model.py` | ModelRegistryEntry, RollbackRequest |

### Backend API
| Path | Responsibility |
|---|---|
| `backend/api/deps.py` | get_db(), get_current_user(), require_planner() |
| `backend/api/routes/auth.py` | POST /api/v1/auth/login |
| `backend/api/routes/forecasts.py` | GET /api/v1/forecasts, /forecasts/accuracy |
| `backend/api/routes/drift.py` | GET /api/v1/drift/alerts, /drift/report/{store_id} |
| `backend/api/routes/agents.py` | GET /api/v1/agents/decisions |
| `backend/api/routes/models.py` | GET /api/v1/models/registry, POST /models/{name}/rollback |
| `backend/api/routes/review_queue.py` | GET+POST /api/v1/review-queue |
| `backend/api/routes/overrides.py` | POST /api/v1/overrides |
| `backend/api/routes/kpis.py` | GET /api/v1/kpis |

### Backend agents
| Path | Responsibility |
|---|---|
| `backend/agents/state.py` | AgentState TypedDict (all fields) |
| `backend/agents/prompts.py` | All OpenAI prompt templates |
| `backend/agents/safety.py` | CircuitBreaker class |
| `backend/agents/nodes/monitoring.py` | MonitoringNode stub |
| `backend/agents/nodes/diagnosis.py` | DiagnosisNode stub (gpt-4o-mini) |
| `backend/agents/nodes/decision.py` | DecisionNode stub |
| `backend/agents/nodes/training.py` | TrainingNode stub |
| `backend/agents/nodes/evaluation.py` | EvaluationNode stub |
| `backend/agents/graph.py` | LangGraph StateGraph wiring |

### Backend models
| Path | Responsibility |
|---|---|
| `backend/models/baseline.py` | ARIMA via StatsForecast stub |
| `backend/models/lightgbm_global.py` | LightGBM global model stub |
| `backend/models/prophet_local.py` | Prophet per-store stub |
| `backend/models/reconciliation.py` | MinT hierarchical reconciliation stub |
| `backend/models/registry.py` | ModelRegistry champion/challenger logic stub |
| `backend/models/backtesting.py` | Walk-forward cross-validation stub |

### Backend pipelines
| Path | Responsibility |
|---|---|
| `backend/pipelines/ingest/m5_loader.py` | DuckDB M5 CSV loader stub |
| `backend/pipelines/ingest/external_signals.py` | Open-Meteo + pytrends stub |
| `backend/pipelines/ingest/kafka_producer.py` | Simulated streaming producer stub |
| `backend/pipelines/features/engineering.py` | DuckDB SQL feature transforms stub |
| `backend/pipelines/features/feature_store.py` | Feast online/offline serving stub |
| `backend/pipelines/features/validation.py` | Great Expectations checks stub |
| `backend/pipelines/prefect_flows.py` | Prefect scheduled flows stub |

### Backend monitoring
| Path | Responsibility |
|---|---|
| `backend/monitoring/drift.py` | Evidently drift reports stub |
| `backend/monitoring/metrics.py` | MAPE, RMSE, business cost calculations |

### Backend entry + migrations
| Path | Responsibility |
|---|---|
| `backend/main.py` | FastAPI app, CORS, 8 routers, /health, WebSocket |
| `backend/alembic.ini` | Alembic config pointing to async DB |
| `backend/alembic/env.py` | Async Alembic env with SQLAlchemy models |

### Backend tests
| Path | Responsibility |
|---|---|
| `backend/tests/conftest.py` | pytest fixtures: async engine, test client |
| `backend/tests/test_api/test_health.py` | Smoke test: GET /health → 200 |
| `backend/tests/test_models/test_metrics.py` | Unit test: compute_mape correctness |
| `backend/tests/test_agents/test_safety.py` | Unit test: CircuitBreaker logic |

### Frontend config
| Path | Responsibility |
|---|---|
| `frontend/package.json` | All dependencies pinned |
| `frontend/vite.config.ts` | /api and /ws proxy |
| `frontend/tsconfig.json` | strict: true |
| `frontend/tailwind.config.ts` | content: src/** |
| `frontend/postcss.config.js` | tailwindcss + autoprefixer |
| `frontend/index.html` | Vite entry HTML |

### Frontend source
| Path | Responsibility |
|---|---|
| `frontend/src/main.tsx` | ReactDOM.createRoot entry |
| `frontend/src/App.tsx` | Router + ProtectedLayout |
| `frontend/src/types/api.ts` | All TypeScript API interfaces |
| `frontend/src/lib/axios.ts` | Axios instance + auth interceptors |
| `frontend/src/lib/queryClient.ts` | TanStack Query client config |
| `frontend/src/store/authStore.ts` | Zustand auth state with persist |
| `frontend/src/store/alertStore.ts` | Zustand alert count state |
| `frontend/src/hooks/useForecasts.ts` | React Query forecast hooks |
| `frontend/src/hooks/useDrift.ts` | React Query drift hooks |
| `frontend/src/hooks/useAgentDecisions.ts` | React Query agent hooks |
| `frontend/src/hooks/useAgentEvents.ts` | WebSocket hook |
| `frontend/src/hooks/useModels.ts` | React Query models hooks |
| `frontend/src/hooks/useReviewQueue.ts` | React Query review queue hooks |
| `frontend/src/hooks/useKPIs.ts` | React Query KPI hooks |
| `frontend/src/components/layout/Sidebar.tsx` | NavLink sidebar |
| `frontend/src/components/layout/Header.tsx` | Header with alerts + logout |
| `frontend/src/components/charts/ForecastChart.tsx` | Recharts line chart |
| `frontend/src/components/charts/AccuracyTrend.tsx` | Recharts accuracy chart |
| `frontend/src/components/charts/DriftChart.tsx` | Recharts drift chart |
| `frontend/src/components/ui/Badge.tsx` | Severity badge |
| `frontend/src/components/ui/KPICard.tsx` | KPI metric card |
| `frontend/src/components/ui/DataTable.tsx` | Generic table |
| `frontend/src/components/ui/SlideOver.tsx` | Planner override panel |
| `frontend/src/pages/Login.tsx` | Login form |
| `frontend/src/pages/Dashboard.tsx` | KPI overview |
| `frontend/src/pages/Forecasts.tsx` | Forecast chart + table |
| `frontend/src/pages/Drift.tsx` | Drift alerts |
| `frontend/src/pages/Agents.tsx` | Agent decision log |
| `frontend/src/pages/ReviewQueue.tsx` | PLANNER approval queue |
| `frontend/src/pages/Models.tsx` | Model registry |

---

## Task 1: Root tooling

**Files:**
- Create: `Makefile`
- Create: `.env.example`
- Create: `.gitignore`
- Create: `README.md`

- [ ] **Step 1: Create Makefile**

```makefile
.PHONY: up down backend frontend migrate test lint ingest train simulate

up:
	docker-compose -f docker/docker-compose.yml up -d

down:
	docker-compose -f docker/docker-compose.yml down

backend:
	cd backend && uvicorn main:app --reload --port 8000

frontend:
	cd frontend && npm run dev

migrate:
	cd backend && alembic upgrade head

test:
	cd backend && pytest tests/ -v
	cd frontend && npx vitest run

lint:
	cd backend && ruff check .
	cd frontend && npx tsc --noEmit

ingest:
	cd backend && python -m pipelines.ingest.m5_loader

train:
	cd backend && python -m models.lightgbm_global

simulate:
	cd backend && python -m experiments.simulate_drift
```

- [ ] **Step 2: Create .env.example**

```bash
# Application
APP_ENV=development
SECRET_KEY=change-me-to-a-random-32-char-string
ACCESS_TOKEN_EXPIRE_MINUTES=1440

# OpenAI
OPENAI_API_KEY=sk-your-key-here
OPENAI_ORG_ID=org-your-org-id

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

# Feast
FEAST_REPO_PATH=./backend/feature_repo

# Frontend (Vite)
VITE_API_BASE_URL=http://localhost:8000
VITE_WS_BASE_URL=ws://localhost:8000
```

- [ ] **Step 3: Create .gitignore**

```
.env
/data/raw/
/mlflow-artifacts/
__pycache__/
*.pyc
*.pyo
*.pyd
.Python
*.egg-info/
dist/
build/
.eggs/
node_modules/
frontend/dist/
.pytest_cache/
.ruff_cache/
.mypy_cache/
*.db
*.sqlite3
.DS_Store
```

- [ ] **Step 4: Create README.md** (see Task 1 Step 4 in the full plan)

- [ ] **Step 5: Verify files exist**

Run: `ls -la` in project root
Expected: Makefile, .env.example, .gitignore, README.md all present

- [ ] **Step 6: Commit**

```bash
git add Makefile .env.example .gitignore README.md
git commit -m "scaffold: root tooling — Makefile, .env.example, .gitignore, README"
```

---

## Task 2: Directory stubs

**Files:** 5 `.gitkeep` files in `data/` and `experiments/`

- [ ] **Step 1: Create directory placeholders**

Create empty files at:
- `data/raw/.gitkeep`
- `data/processed/.gitkeep`
- `data/features/.gitkeep`
- `experiments/backtest_results/.gitkeep`
- `experiments/simulations/.gitkeep`

- [ ] **Step 2: Commit**

```bash
git add data/ experiments/
git commit -m "scaffold: data and experiments directory stubs"
```

---

## Task 3: Docker infrastructure

**Files:** `docker/docker-compose.yml`, `docker/nginx.conf`, `docker/mlflow/Dockerfile`

- [ ] **Step 1: Write docker/docker-compose.yml** (6 services with healthchecks)
- [ ] **Step 2: Write docker/nginx.conf**
- [ ] **Step 3: Write docker/mlflow/Dockerfile**
- [ ] **Step 4: Commit**

---

## Task 4: Backend requirements

**Files:** `backend/requirements.base.txt`, `backend/requirements.ml.txt`

- [ ] **Step 1: Write requirements.base.txt**
- [ ] **Step 2: Write requirements.ml.txt**
- [ ] **Step 3: Commit**

---

## Task 5: Backend core layer

**Files:** config.py, database.py, auth.py, logging.py, exceptions.py

- [ ] **Step 1: Write backend/core/config.py**
- [ ] **Step 2: Write backend/core/database.py**
- [ ] **Step 3: Write backend/core/auth.py**
- [ ] **Step 4: Write backend/core/logging.py**
- [ ] **Step 5: Write backend/core/exceptions.py**
- [ ] **Step 6: Commit**

---

## Task 6: Backend schemas

**Files:** user.py, forecast.py, agent.py, model.py

- [ ] **Step 1–4: Write all 4 schema files**
- [ ] **Step 5: Commit**

---

## Task 7: Backend API layer

**Files:** deps.py + 8 route files

- [ ] **Step 1: Write backend/api/deps.py**
- [ ] **Steps 2–9: Write all 8 route stubs**
- [ ] **Step 10: Commit**

---

## Task 8: Agent state, prompts, safety

**Files:** state.py, prompts.py, safety.py

- [ ] **Step 1–3: Write all 3 agent support files**
- [ ] **Step 4: Commit**

---

## Task 9: Agent nodes

**Files:** monitoring.py, diagnosis.py, decision.py, training.py, evaluation.py

- [ ] **Steps 1–5: Write all 5 node stubs**
- [ ] **Step 6: Commit**

---

## Task 10: Agent graph

**File:** backend/agents/graph.py

- [ ] **Step 1: Write the LangGraph StateGraph**
- [ ] **Step 2: Commit**

---

## Task 11: ML model stubs

**Files:** baseline.py, lightgbm_global.py, prophet_local.py, reconciliation.py, registry.py, backtesting.py

- [ ] **Steps 1–6: Write all 6 model stubs**
- [ ] **Step 7: Commit**

---

## Task 12: Pipeline stubs

**Files:** m5_loader.py, external_signals.py, kafka_producer.py, engineering.py, feature_store.py, validation.py, prefect_flows.py

- [ ] **Steps 1–7: Write all pipeline stubs**
- [ ] **Step 8: Commit**

---

## Task 13: Monitoring stubs

**Files:** drift.py, metrics.py

- [ ] **Steps 1–2: Write monitoring files**
- [ ] **Step 3: Commit**

---

## Task 14: Backend main.py + alembic

**Files:** main.py, alembic.ini, alembic/env.py, alembic/versions/.gitkeep

- [ ] **Steps 1–4: Write entry point and migration scaffold**
- [ ] **Step 5: Verify** — `python -c "from backend.main import app; print('OK')"` from project root
- [ ] **Step 6: Commit**

---

## Task 15: Backend tests scaffold

**Files:** conftest.py, test_health.py, test_metrics.py, test_safety.py

- [ ] **Steps 1–4: Write test files**
- [ ] **Step 5: Run** — `cd backend && pytest tests/ -v`
- [ ] **Step 6: Commit**

---

## Task 16: Frontend config files

**Files:** package.json, vite.config.ts, tsconfig.json, tailwind.config.ts, postcss.config.js, index.html

- [ ] **Steps 1–6: Write all config files**
- [ ] **Step 7: Commit**

---

## Task 17: Frontend core src

**Files:** main.tsx, App.tsx, types/api.ts, lib/axios.ts, lib/queryClient.ts, store/authStore.ts, store/alertStore.ts

- [ ] **Steps 1–7: Write all core source files**
- [ ] **Step 8: Commit**

---

## Task 18: Frontend hooks

**Files:** 7 hook files

- [ ] **Steps 1–7: Write all hooks**
- [ ] **Step 8: Commit**

---

## Task 19: Frontend components

**Files:** Sidebar, Header, ForecastChart, AccuracyTrend, DriftChart, Badge, KPICard, DataTable, SlideOver

- [ ] **Steps 1–9: Write all components**
- [ ] **Step 10: Commit**

---

## Task 20: Frontend pages

**Files:** Login, Dashboard, Forecasts, Drift, Agents, ReviewQueue, Models

- [ ] **Steps 1–7: Write all pages**
- [ ] **Step 8: Commit**

---

## Definition of Done Checklist

- [ ] `uvicorn backend.main:app` starts without import errors
- [ ] `npm run dev` starts without TypeScript errors (after npm install)
- [ ] `docker-compose -f docker/docker-compose.yml up -d` brings up all 6 services
- [ ] Every Python file has correct imports, class/function stubs, and TODO markers
- [ ] Every TypeScript file has correct types, no `any`, and TODO markers
- [ ] .env.example covers all variables needed to run the stack
