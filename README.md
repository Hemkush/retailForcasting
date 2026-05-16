# Demand-IQ

Autonomous demand forecasting and self-improving ML system for retail / supply chain.

Demand-IQ continuously forecasts product demand across stores and SKUs, detects when
forecast accuracy degrades, diagnoses the root cause using an LLM agent, and automatically
retrains and promotes better models — with a human-in-the-loop approval layer for
high-risk decisions.

---

## What It Does

| Capability | Details |
|---|---|
| **Demand forecasting** | 28-day horizon, per store-item, with calibrated 80% prediction intervals |
| **Three model classes** | LightGBM (global), Prophet (per store), ARIMA baseline (per series) |
| **Autonomous retraining** | LangGraph agent monitors MAPE, detects drift, diagnoses root cause, retrains |
| **Champion / challenger** | New models only promote if MAPE improves >= 2% and coverage >= 78% |
| **Human-in-the-loop** | EXTERNAL_SHOCK and DATA_QUALITY root causes always queue for human approval |
| **Circuit breaker** | Halts autonomous retraining after 3 consecutive failed promotions |
| **Business cost metric** | Underforecast * 2.0 + overforecast * 0.5 (stockout costs more than overstock) |

---

## Tech Stack

| Layer | Technology |
|---|---|
| Data processing | DuckDB (SQL on Parquet, >100k rows), Polars (small transforms) |
| Data storage | Apache Parquet + Delta Lake, PostgreSQL 15 |
| Streaming | Apache Kafka (Docker) |
| Feature cache | Redis 7 — online feature store, 24h TTL |
| ML models | LightGBM, Prophet, StatsForecast (AutoARIMA) |
| Hyperparameter tuning | Optuna (50 trials, TPE sampler) |
| Experiment tracking | MLflow (self-hosted, port 5001) |
| Agent framework | LangGraph (StateGraph) |
| LLM | OpenAI gpt-4o-mini (diagnosis, decision) |
| Pipeline orchestration | Prefect OSS |
| Drift detection | Evidently AI OSS |
| Data validation | Great Expectations |
| Backend API | FastAPI (Python 3.11), async SQLAlchemy |
| Frontend | React 18 + TypeScript + Vite + Tailwind CSS |
| Monitoring | Grafana (port 3001) |

---

## Prerequisites

- Python 3.11+
- Node.js 18+
- Docker Desktop
- `make` (Windows: install via Git Bash or Chocolatey)
- M5 dataset CSVs downloaded to `data/raw/m5/` (see [Getting the Data](#getting-the-data))
- OpenAI API key

---

## Quick Start

```bash
# 1. Copy and fill in environment variables
cp .env.example .env
# Edit .env: set OPENAI_API_KEY, POSTGRES_PASSWORD, etc.

# 2. Start infrastructure (postgres, redis, kafka, mlflow, grafana, nginx)
make up

# 3. Install backend dependencies
cd backend
python -m venv venv
source venv/bin/activate        # Windows: venv\Scripts\activate
pip install -r requirements.base.txt -r requirements.ml.txt

# 4. Run database migrations
alembic upgrade head

# 5. Seed demo data
python seeds/demo_portfolio.py

# 6. Install frontend dependencies
cd ../frontend && npm install
```

**Start dev servers (two terminals):**

```bash
# Terminal 1 — API (http://localhost:8000)
make backend

# Terminal 2 — Frontend (http://localhost:5173)
make frontend
```

| Service | URL | Credentials |
|---|---|---|
| Frontend | http://localhost:5173 | see demo credentials below |
| API docs (Swagger) | http://localhost:8000/docs | — |
| MLflow UI | http://localhost:5001 | — |
| Grafana dashboards | http://localhost:3001 | admin / admin |

---

## Grafana Monitoring Dashboard

Grafana is fully pre-provisioned — no manual configuration needed. When you run
`make up`, Grafana automatically loads the **DemandIQ Overview** dashboard as its
home page. No clicking through the UI to add a datasource or import JSON.

**Access:** http://localhost:3001 — login with `admin` / `admin`

### What auto-provisions on first start

| File | Purpose |
|---|---|
| `docker/grafana/provisioning/datasources/postgres.yml` | Registers PostgreSQL as the default datasource (uid: `demand_iq_pg`) |
| `docker/grafana/provisioning/dashboards/dashboards.yml` | Tells Grafana to scan the dashboards folder every 30 seconds |
| `docker/grafana/provisioning/dashboards/demand_iq_overview.json` | The 11-panel overview dashboard |

### Dashboard sections

**System Health** — four stat tiles updated in real time:
- Circuit breaker state (green = CLOSED, red = OPEN)
- Active HIGH and MEDIUM severity drift alerts
- Manual overrides submitted in the last 7 days
- Champion model MAPE (threshold colouring: green < 15%, yellow < 25%, red ≥ 25%)

**Forecast Accuracy** — two panels:
- MAPE trend over time: "MAPE Before Retraining" vs "MAPE After Retraining" line chart (sourced from `agent_decisions`)
- Override distribution by reason code (PROMO_NOT_IN_DATA, LOCAL_KNOWLEDGE, SUPPLY_CONSTRAINT, OTHER) — donut chart

**Drift and Agent Activity** — two panels:
- Drift alerts per day stacked by severity (HIGH / MEDIUM / LOW)
- Agent decision volume per day broken down by node (MonitoringNode, DiagnosisNode, DecisionNode, TrainingNode, EvaluationNode, OverrideSignal)

**Override Accuracy** — two panels:
- Override MAPE delta by reason code: `override_mape − model_mape` over time (positive = override was less accurate than the model)
- Per-store override accuracy table: avg override MAPE vs model MAPE side-by-side with row count

### Refreshing with real data

All SQL queries use Grafana's `$__timeFrom()` / `$__timeTo()` macros, so the time
range picker in the top-right corner filters every panel simultaneously.
Default range: last 7 days, auto-refresh: 1 minute.

Once you seed demo data (`python seeds/demo_data.py`) or ingest real M5 data, every
panel populates automatically — no dashboard edits required.

### Resetting Grafana

Grafana state (saved annotations, user preferences) lives in the `grafana_data`
Docker volume. To reset to the provisioned defaults:

```bash
docker-compose down -v          # removes all volumes including grafana_data
make up                         # re-creates with clean provisioning
```

---

## Getting the Data

The system uses the **Walmart M5 Forecasting** dataset (30,490 series, 10 stores, 1,913 days).

1. Download from [Kaggle M5 competition](https://www.kaggle.com/competitions/m5-forecasting-accuracy/data)
2. Place the three CSV files in `data/raw/m5/`:
   - `sales_train_evaluation.csv`
   - `calendar.csv`
   - `sell_prices.csv`

> These files are git-ignored (`data/raw/` is never committed — files are too large).

---

## Running the ML Pipeline

Run each step from the `backend/` directory with the virtualenv active.

### Step 1 — Ingest raw data

Converts M5 CSVs to Parquet using DuckDB (wide-to-long pivot, calendar join, price join).
Optionally fetches historical weather from Open-Meteo for all 10 store locations.

```bash
python -m pipelines.ingest --dataset m5
python -m pipelines.ingest --dataset m5 --skip-weather      # skip weather fetch
python -m pipelines.ingest --dataset m5 --skip-validation   # skip GE quality checks
```

Output: `data/processed/m5_clean.parquet` (~400 MB, ~58M rows)

### Step 2 — Build features

Computes 23 engineered features via DuckDB SQL window functions. All features
use `ROWS BETWEEN N PRECEDING AND 1 PRECEDING` — no future data leakage.

```bash
python -m pipelines.features
```

Features produced: lag_1/7/14/28, rolling 7/28-day mean+std, day-of-week, week-of-year,
month, is_weekend, days_to/after holiday, snap_flag, sell_price, price_change_pct, store_sales_7d,
plus encoded categoricals (dept, category, state, event names).

Output: `data/features/m5_features.parquet` (~600 MB)

### Step 3 — Train models

```bash
# LightGBM global model (recommended — best accuracy)
python -m models.train --model lightgbm --experiment phase3-baseline

# With Optuna HPO (50 trials, ~2 hours):
python -m models.train --model lightgbm --n-trials 50 --experiment phase3-baseline

# ARIMA baseline (per series, ~20-60 min for all 30k series)
python -m models.train --model arima --experiment phase3-baseline

# Prophet (per store aggregate, ~10 min)
python -m models.train --model prophet --experiment phase3-baseline
```

Flags:

| Flag | Default | Description |
|---|---|---|
| `--model` | required | `lightgbm`, `arima`, or `prophet` |
| `--experiment` | `demand-iq` | MLflow experiment name |
| `--n-trials` | `50` | Optuna HPO trials (0 = skip, use default params) |
| `--holdout-days` | `28` | Days reserved for holdout evaluation |
| `--skip-backtest` | off | Skip 4-fold walk-forward CV |
| `--skip-register` | off | Skip MLflow Model Registry step |

### Step 4 — Walk-forward backtest

Runs 4-fold cross-validation (non-overlapping 28-day windows from the tail of the dataset).
Saves a JSON results file and a self-contained HTML visual report.

```bash
python -m models.backtest --model lightgbm --experiment phase3-baseline
```

Output: `experiments/backtest_results/lightgbm_global_{timestamp}.{json,html}`

---

## ML Model Details

### LightGBM Global Model

One model trained on all stores and items simultaneously. Three quantile boosters
(p10 / p50 / p90) produce calibrated 80% prediction intervals without assuming
a Gaussian error distribution.

- **25 features:** 18 numeric + 7 label-encoded categoricals
- **Hyperparameter tuning:** Optuna TPE sampler, 50 trials, objective = holdout MAPE
- **Intervals:** Quantile regression loss (pinball loss) at alpha = 0.1 / 0.5 / 0.9
- **Serialization:** `booster.model_to_string()` via joblib — version-stable format

### ARIMA Baseline

AutoARIMA via StatsForecast — fits 30,490 per-series models in parallel using
multi-core Rust computation. Weekly seasonality (`season_length=7`). Used as
the performance floor that any production model must beat.

### Prophet Local

One Prophet model per store (10 total), trained on the store-level daily sales aggregate.
Multiplicative seasonality mode. Outputs are labelled `item_id = "{store_id}_total"` since
Prophet does not produce per-SKU forecasts.

---

## Evaluation Metrics

| Metric | Formula | Target |
|---|---|---|
| MAPE | `mean(|actual - forecast| / max(actual, 1)) * 100` | Lower is better |
| RMSE | `sqrt(mean((actual - forecast)^2))` | Lower is better |
| 80% Coverage | `mean(actual in [lower_80, upper_80])` | 78–82% |
| Business Cost | `sum(underforecast * 2.0 + overforecast * 0.5)` | Lower is better |

Model promotion requires: **coverage >= 78%** AND **MAPE improves >= 2% relative** over champion.

---

## Agent Architecture

Five LangGraph nodes wired as a conditional state machine:

```
MonitoringNode
  |-- drift=False --> END
  |-- drift=True
        |
   DiagnosisNode  (gpt-4o-mini: classify root cause)
        |
   DecisionNode   (gpt-4o-mini: select action)
        |-- human review required --> END (queued)
        |-- autonomous ok
              |
         TrainingNode   (retrain model, log to MLflow)
              |
         EvaluationNode (promote or reject challenger)
              |
             END
```

Root causes: `PROMOTION_EFFECT`, `SEASONALITY_SHIFT`, `GRADUAL_DRIFT`,
`EXTERNAL_SHOCK`, `DATA_QUALITY`, `NEW_PRODUCT`

Human review is always required for `EXTERNAL_SHOCK` and `DATA_QUALITY`.
The circuit breaker opens after 3 consecutive failed promotions, routing all
decisions to the human review queue until a PLANNER resets it manually.

---

## Project Structure

```
demand-iq/
├── backend/
│   ├── agents/
│   │   ├── graph.py              LangGraph StateGraph (5 nodes)
│   │   ├── state.py              AgentState TypedDict
│   │   ├── safety.py             Circuit breaker
│   │   ├── prompts.py            All LLM prompt templates
│   │   └── nodes/                monitoring, diagnosis, decision, training, evaluation
│   ├── models/
│   │   ├── baseline.py           ARIMA via StatsForecast
│   │   ├── lightgbm_global.py    LightGBM 3-quantile global model
│   │   ├── prophet_local.py      Prophet per-store model
│   │   ├── registry.py           MLflow champion/challenger management
│   │   ├── backtesting.py        Walk-forward CV + HTML report
│   │   ├── mlflow_utils.py       Shared tags + autolog helpers
│   │   ├── train.py              Training CLI entry point
│   │   └── backtest.py           Backtest CLI entry point
│   ├── pipelines/
│   │   ├── ingest/
│   │   │   ├── m5_loader.py      M5 CSV -> Parquet (DuckDB ETL)
│   │   │   ├── external_signals.py  Open-Meteo weather + pytrends
│   │   │   └── kafka_producer.py Simulated streaming producer
│   │   ├── features/
│   │   │   ├── engineering.py    23-feature DuckDB SQL pipeline
│   │   │   ├── feature_store.py  Redis online + Parquet offline serving
│   │   │   └── validation.py     Great Expectations + DuckDB checks
│   │   └── prefect_flows.py      Scheduled hourly monitor flow
│   ├── monitoring/
│   │   ├── drift.py              Evidently PSI drift reports
│   │   └── metrics.py            MAPE, RMSE, coverage, business cost
│   ├── api/routes/               FastAPI REST endpoints
│   ├── core/                     Config, DB engine, auth, logging
│   └── seeds/demo_portfolio.py   Seeds demo data
├── frontend/src/
│   ├── pages/                    Dashboard, Forecasts, Drift, Agents, ReviewQueue, Models
│   ├── components/               Charts, KPICard, DataTable, SlideOver
│   └── hooks/                    React Query hooks for all API calls
├── data/
│   ├── raw/m5/                   Source CSVs (git-ignored, download separately)
│   ├── processed/                m5_clean.parquet, weather.parquet
│   └── features/                 m5_features.parquet, metadata JSON
├── experiments/
│   └── backtest_results/         JSON + HTML backtest reports
├── docker/
│   ├── docker-compose.yml        All infra services (postgres, redis, kafka, mlflow, grafana, nginx)
│   ├── nginx.conf                Reverse proxy: /api -> FastAPI, / -> React build
│   ├── mlflow/Dockerfile         MLflow tracking server with psycopg2
│   └── grafana/provisioning/
│       ├── datasources/postgres.yml          Auto-wires PostgreSQL datasource
│       ├── dashboards/dashboards.yml         File-based dashboard provider config
│       └── dashboards/demand_iq_overview.json  11-panel DemandIQ overview dashboard
├── docs/
│   └── TECHNICAL_OVERVIEW.md     Full pipeline and ML documentation
└── mlflow-artifacts/             MLflow artifact store (git-ignored)
```

---

## Environment Variables

Copy `.env.example` to `.env` and fill in the values below.

```bash
# OpenAI (required for agent nodes)
OPENAI_API_KEY=sk-...
OPENAI_MODEL=gpt-4o-mini

# Database
POSTGRES_HOST=localhost
POSTGRES_PORT=5432
POSTGRES_DB=demandiq
POSTGRES_USER=demandiq
POSTGRES_PASSWORD=changeme

# Redis
REDIS_HOST=localhost
REDIS_PORT=6379

# Kafka
KAFKA_BOOTSTRAP_SERVERS=localhost:9092

# MLflow
MLFLOW_TRACKING_URI=http://localhost:5001
MLFLOW_EXPERIMENT_NAME=demand-iq

# App
SECRET_KEY=your-secret-key-min-32-chars
APP_ENV=development
```

See [.env.example](.env.example) for the complete list.

---

## Make Targets

```bash
make up          # Start all Docker infra services (postgres, redis, kafka, mlflow, grafana)
make down        # Stop all Docker infra services
make backend     # uvicorn FastAPI dev server (port 8000)
make frontend    # Vite dev server (port 5173)
make migrate     # alembic upgrade head
make test        # pytest backend/tests/ + vitest run
make lint        # ruff check backend/ + tsc --noEmit
make ingest      # python -m pipelines.ingest --dataset m5
make train       # python -m models.train --model lightgbm
make backtest    # python -m models.backtest --model lightgbm
make simulate    # python -m experiments.simulate_drift
```

---

## Documentation

Full technical documentation covering the data pipeline, feature engineering,
ML techniques, agent architecture, and MLflow tracking:

**[docs/TECHNICAL_OVERVIEW.md](docs/TECHNICAL_OVERVIEW.md)**

Topics covered: DuckDB ETL steps, all 23 engineered features and why each one exists,
point-in-time correctness, feature store lookup flow, Great Expectations validation,
quantile regression for prediction intervals, Optuna HPO search space, walk-forward
CV methodology, business cost formula, LangGraph state machine, root cause taxonomy,
circuit breaker rules, MLflow autolog integration.

---

## User Roles

| Role | Permissions |
|---|---|
| `ANALYST` | Read-only: view forecasts, drift alerts, agent decisions, model registry |
| `PLANNER` | Read + write: approve/reject review queue items, submit manual overrides, rollback models, reset circuit breaker |

Default demo credentials are seeded by `python seeds/demo_data.py`.

| User | Password | Role |
|---|---|---|
| `planner@demandiq.dev` | `planner123` | PLANNER — full read/write, approvals, overrides |
| `analyst@demandiq.dev` | `analyst123` | ANALYST — read-only |
