# Demand-IQ Monorepo Scaffold — Design Spec
Date: 2026-04-27
Status: Approved

---

## 1. Goal

Create a complete working-stub monorepo scaffold for the Demand-IQ autonomous demand
forecasting system. Every file must be syntactically valid and runnable on day one
(uvicorn starts, npm run dev starts) with no business logic yet implemented.

---

## 2. Decisions Made

| Decision | Choice | Reason |
|---|---|---|
| Infra vs app containers | Hybrid — infra in Docker, app runs locally | Fewer containers = less RAM/CPU on Windows; faster hot-reload |
| Scaffold depth | Working stubs — imports + skeletons + TODO markers | Runnable from day one; logic added per phase |
| File generation method | Manual (Write tool) — no shell bootstrap | Reliable on Windows, no npm/node required upfront |

---

## 3. Repository Layout

```
demand-iq/                          (root = retailForcasting/)
├── CLAUDE.md
├── README.md
├── Makefile
├── .env.example
├── .gitignore
├── backend/
├── frontend/
├── docker/
├── data/
│   ├── raw/           (gitignored)
│   ├── processed/
│   └── features/
├── docs/
│   └── superpowers/specs/
├── experiments/
│   ├── backtest_results/
│   └── simulations/
└── mlflow-artifacts/  (gitignored)
```

---

## 4. Backend Structure

### Entry point
- `backend/main.py` — FastAPI app, registers all 8 routers, CORS middleware, WebSocket endpoint

### Layers (each file = working stub with imports + skeleton + TODO)
- `core/` — config.py (Pydantic Settings), database.py (async SQLAlchemy), auth.py (JWT), logging.py, exceptions.py
- `api/deps.py` — get_db(), get_current_user()
- `api/routes/` — 8 route files, one per CLAUDE.md endpoint group
- `agents/state.py` — AgentState TypedDict (all fields from CLAUDE.md Section 7)
- `agents/graph.py` — LangGraph StateGraph with 5 nodes wired, no logic
- `agents/nodes/` — 5 node files (monitoring, diagnosis, decision, training, evaluation)
- `agents/safety.py` — CircuitBreaker class skeleton
- `agents/prompts.py` — prompt template stubs for each node
- `models/` — 6 model files (baseline, lightgbm, prophet, reconciliation, registry, backtesting)
- `pipelines/ingest/` — m5_loader, external_signals, kafka_producer
- `pipelines/features/` — engineering, feature_store, validation
- `pipelines/prefect_flows.py`
- `monitoring/` — drift.py (Evidently), metrics.py (MAPE/RMSE/cost)
- `schemas/` — 4 Pydantic schema files

### Dependencies
- `requirements.base.txt` — fastapi, uvicorn, sqlalchemy[asyncio], asyncpg, alembic, redis, python-jose, passlib, slowapi, pydantic-settings, langchain-openai, langgraph, tenacity, pytest, pytest-asyncio, httpx, ruff
- `requirements.ml.txt` — lightgbm, prophet, statsforecast, neuralforecast, vectorbt, evidently, mlflow, feast, optuna, duckdb, polars, pyspark, kafka-python, prefect, great-expectations, openmeteo-requests, pytrends, holidays, feedparser

---

## 5. Frontend Structure

### Config files
- `package.json` — react@18, typescript, vite, tailwindcss, recharts, zustand, @tanstack/react-query@5, axios, react-router-dom@6, react-hook-form, zod, lucide-react
- `vite.config.ts` — proxy: /api → http://localhost:8000, ws paths → ws://localhost:8000
- `tsconfig.json` — strict: true
- `tailwind.config.ts` — content paths covering src/**

### Source structure
- `src/types/api.ts` — all API response TypeScript interfaces from CLAUDE.md Section 6
- `src/lib/` — axios.ts (base URL + auth interceptor), queryClient.ts
- `src/store/` — authStore.ts (Zustand), alertStore.ts (Zustand)
- `src/hooks/` — 7 React Query hooks (one per resource)
- `src/components/layout/` — Sidebar.tsx, Header.tsx
- `src/components/charts/` — ForecastChart, AccuracyTrend, DriftChart (Recharts stubs)
- `src/components/ui/` — Badge, KPICard, DataTable, SlideOver
- `src/pages/` — 7 pages (Login, Dashboard, Forecasts, Drift, Agents, ReviewQueue, Models)

All pages render a heading + placeholder text. npm run dev starts without errors after npm install.

---

## 6. Docker / Infra

File: `docker/docker-compose.yml`

| Service | Image | Port | Notes |
|---|---|---|---|
| postgres | postgres:15-alpine | 5432 | named volume, healthcheck |
| redis | redis:7-alpine | 6379 | named volume, healthcheck |
| zookeeper | confluentinc/cp-zookeeper:7.5 | 2181 | |
| kafka | confluentinc/cp-kafka:7.5 | 9092 | depends_on: zookeeper |
| mlflow | custom Dockerfile | 5001 | depends_on: postgres |
| grafana | grafana/grafana:10-oss | 3001 | named volume |

Additional files:
- `docker/nginx.conf` — /api proxy + static file serving
- `docker/mlflow/Dockerfile` — mlflow server with postgres backend store

---

## 7. Root Tooling

### Makefile targets
make up, make down, make backend, make frontend, make migrate, make test, make lint, make ingest, make train, make simulate

### .env.example
All 17 environment variables from CLAUDE.md Section 10 with placeholder values and inline comments.

### README.md
Sections: Prerequisites, Quick Start (4 steps), Running Dev Servers, Environment Variables, Project Structure.

### .gitignore
Excludes: .env, /data/raw/, /mlflow-artifacts/, __pycache__/, *.pyc, node_modules/, dist/, .pytest_cache/, .ruff_cache/

---

## 8. Definition of Done

- [ ] `uvicorn backend.main:app` starts without import errors
- [ ] `npm run dev` starts without TypeScript errors (after npm install)
- [ ] `docker-compose -f docker/docker-compose.yml up -d` brings up all 6 services
- [ ] Every Python file has correct imports, class/function stubs, and TODO markers
- [ ] Every TypeScript file has correct types, no `any`, and TODO markers
- [ ] .env.example covers all variables needed to run the stack
