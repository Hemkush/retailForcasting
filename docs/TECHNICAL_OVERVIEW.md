# Demand-IQ: Technical Overview

**System:** Autonomous demand forecasting and self-improving ML pipeline for retail / supply chain  
**Dataset:** Walmart M5 Forecasting (30,490 series, 10 stores, 1,913 days)  
**Stack:** DuckDB · LightGBM · Prophet · StatsForecast · LangGraph · MLflow · Redis · Kafka

---

## Table of Contents

1. [Architecture at a Glance](#1-architecture-at-a-glance)
2. [Data Sources](#2-data-sources)
3. [Data Ingestion Pipeline](#3-data-ingestion-pipeline)
4. [Streaming Layer (Kafka)](#4-streaming-layer-kafka)
5. [Feature Engineering](#5-feature-engineering)
6. [Feature Store (Redis + Parquet)](#6-feature-store-redis--parquet)
7. [Data Validation](#7-data-validation)
8. [Machine Learning Models](#8-machine-learning-models)
9. [Hyperparameter Tuning](#9-hyperparameter-tuning)
10. [Backtesting & Evaluation Metrics](#10-backtesting--evaluation-metrics)
11. [Model Registry (Champion / Challenger)](#11-model-registry-champion--challenger)
12. [Agent Architecture (LangGraph)](#12-agent-architecture-langgraph)
13. [MLflow Experiment Tracking](#13-mlflow-experiment-tracking)
14. [Pipeline Orchestration (Prefect)](#14-pipeline-orchestration-prefect)
15. [Running the Full Pipeline](#15-running-the-full-pipeline)

---

## 1. Architecture at a Glance

```
Raw CSVs (M5 Kaggle)
       |
       v
[Ingest Pipeline]  <-- python -m pipelines.ingest --dataset m5
  DuckDB ETL: wide -> long, join calendar + prices
       |
       v
data/processed/m5_clean.parquet
       |
       v
[Feature Pipeline]  <-- python -m pipelines.features
  DuckDB SQL: lags, rolling stats, calendar, price, SNAP, holidays
       |
       v
data/features/m5_features.parquet
       |
  +----+----+
  |         |
  v         v
Redis    Parquet
(online  (offline
serving) training)
  |         |
  v         v
[ML Models]  <-- python -m models.train --model lightgbm
  ARIMA baseline  (per store-item)
  LightGBM global (all stores/items, 3 quantile boosters)
  Prophet local   (per store, store-level aggregates)
       |
       v
MLflow Experiment Tracking
  autolog captures LightGBM params + training metrics
  custom metrics: MAPE, RMSE, 80% coverage, business cost
       |
       v
[Model Registry]
  Staging (challenger) -> compare -> Production (champion)
  rollback to Archived if promotion fails
       |
       v
[Agent Layer]  <-- LangGraph StateGraph
  MonitoringNode -> DiagnosisNode -> DecisionNode -> TrainingNode -> EvaluationNode
  gpt-4o-mini for root cause classification and action selection
  circuit breaker halts autonomous retraining after 3 consecutive failures
       |
       v
FastAPI REST + WebSocket
  JWT auth (PLANNER / ANALYST roles)
  human review queue for EXTERNAL_SHOCK / DATA_QUALITY diagnoses
```

---

## 2. Data Sources

### 2.1 M5 Forecasting Dataset (Primary)

The M5 dataset is the academic standard for hierarchical retail demand forecasting,
published by Walmart for the 2020 Kaggle M5 competition.

| Property | Value |
|---|---|
| Series count | 30,490 (unique item-store combinations) |
| Time span | 2011-01-29 to 2016-06-19 (1,913 days) |
| Stores | 10 across 3 US states: CA (4), TX (3), WI (3) |
| Product categories | HOBBIES, HOUSEHOLD, FOODS |
| Sub-categories | 7 departments, 3,049 distinct items |
| Download location | `data/raw/m5/` |

**Three source files:**

| File | Rows | Description |
|---|---|---|
| `sales_train_evaluation.csv` | 30,490 | Wide format: one row per item, columns d_1 through d_1913 (daily sales) |
| `calendar.csv` | 1,969 | Maps d_1..d_1969 to calendar dates, US events, SNAP flags per state |
| `sell_prices.csv` | ~6.8 M | Weekly sell prices per store-item combination |

**Why these files need joining:**  
Sales data is stored in a wide matrix format (items as rows, days as columns). The calendar
file provides the actual dates, event names, and SNAP benefit eligibility flags. Prices are
at weekly granularity (by Walmart fiscal week `wm_yr_wk`) and must be joined through the
calendar to align with daily sales records.

### 2.2 External Signals

| Source | Data | API | Cost | Usage |
|---|---|---|---|---|
| Open-Meteo | Historical daily weather for all 10 store locations | REST, no key | Free | temp_max, temp_min, precipitation per store-date |
| Google Trends | Search interest over time for keywords | `pytrends` | Free | Demand context for trending items |

**Store location mapping** (approximate, M5 does not publish exact addresses):

| Store | City | Latitude | Longitude |
|---|---|---|---|
| CA_1 | Los Angeles | 34.05 | -118.24 |
| CA_2 | San Diego | 32.72 | -117.16 |
| CA_3 | San Francisco | 37.77 | -122.42 |
| CA_4 | Sacramento | 38.58 | -121.49 |
| TX_1 | Houston | 29.76 | -95.37 |
| TX_2 | Dallas | 32.78 | -96.80 |
| TX_3 | San Antonio | 29.42 | -98.49 |
| WI_1 | Milwaukee | 43.04 | -87.91 |
| WI_2 | Madison | 43.07 | -89.39 |
| WI_3 | Green Bay | 44.52 | -88.02 |

Weather is fetched via the Open-Meteo historical archive endpoint
(`archive-api.open-meteo.com/v1/archive`) with a 0.5-second pause between
store requests to respect the free-tier rate limit. Output: `data/processed/weather.parquet`.

---

## 3. Data Ingestion Pipeline

**Entry point:** `python -m pipelines.ingest --dataset m5`  
**Source:** `backend/pipelines/ingest/m5_loader.py`  
**Output:** `data/processed/m5_clean.parquet`

### 3.1 Why DuckDB?

The M5 sales file is wide: 30,490 rows x ~1,920 columns = ~58 million values. Loading
this directly into pandas would require 4-8 GB of RAM and several minutes. DuckDB
processes the CSV in streaming fashion, keeps intermediate tables in memory-mapped files,
and writes directly to Parquet without a full in-memory copy. This reduces peak RAM usage
by roughly 10x.

All DuckDB SQL uses forward-slash paths. Windows backslash paths are replaced before
passing to DuckDB (`str(path).replace("\\", "/")`) because DuckDB's SQL parser treats
backslash as an escape character.

### 3.2 Step-by-Step ETL

**Step 1 — Discover day columns dynamically**

```sql
SELECT * FROM read_csv_auto('sales_train_evaluation.csv', header=true) LIMIT 0
```

DuckDB infers column names without loading any rows. Day columns are all columns
not in `{id, item_id, dept_id, cat_id, store_id, state_id}`. This gives us d_1 through d_1913.

**Step 2 — Load wide table into DuckDB in-memory**

```sql
CREATE OR REPLACE TABLE sales_wide AS
SELECT * FROM read_csv_auto('sales_train_evaluation.csv', header=true)
```

**Step 3 — Unpivot wide to long format**

```sql
CREATE OR REPLACE TABLE sales_long AS
UNPIVOT sales_wide
ON "d_1", "d_2", ..., "d_1913"
INTO NAME d_col VALUE sales
```

This transforms 30,490 rows x 1,913 columns into ~58.3 million rows x 3 columns
(`item_id`, `d_col`, `sales`). The original wide table is immediately dropped to free memory.

**Step 4 — Load calendar**

```sql
CREATE OR REPLACE TABLE calendar AS
SELECT
    d AS d_col,
    date::DATE AS date,
    wm_yr_wk,
    CAST(month AS INTEGER) AS month,
    ...
    COALESCE(event_name_1, '') AS event_name_1,
    CAST(snap_CA AS INTEGER) AS snap_CA,
    ...
FROM read_csv_auto('calendar.csv', header=true)
```

Null event names are replaced with empty strings at this stage so downstream
feature engineering does not have to handle nulls in categorical columns.

**Step 5 — Load sell prices**

```sql
CREATE OR REPLACE TABLE sell_prices AS
SELECT store_id, item_id, wm_yr_wk, sell_price
FROM read_csv_auto('sell_prices.csv', header=true)
```

**Step 6 — Join and write final Parquet**

```sql
COPY (
    SELECT s.item_id, s.dept_id, s.cat_id, s.store_id, s.state_id,
           c.date, c.month, c.year, c.wday,
           c.event_name_1, c.event_type_1, c.event_name_2, c.event_type_2,
           c.snap_CA, c.snap_TX, c.snap_WI,
           p.sell_price,
           CAST(s.sales AS INTEGER) AS sales
    FROM sales_long   s
    INNER JOIN calendar    c ON s.d_col    = c.d_col
    LEFT  JOIN sell_prices p ON  s.store_id = p.store_id
                             AND s.item_id  = p.item_id
                             AND c.wm_yr_wk = p.wm_yr_wk
    ORDER BY s.store_id, s.item_id, c.date
) TO 'm5_clean.parquet' (FORMAT PARQUET, COMPRESSION 'zstd')
```

The join to `sell_prices` is a LEFT JOIN because a small fraction of items lack price
records for early dates (items introduced mid-dataset). These rows get `sell_price = NULL`
and are handled in feature engineering via a 4-week average fallback.

**Output schema of `m5_clean.parquet`:**

| Column | Type | Source |
|---|---|---|
| item_id | VARCHAR | sales CSV |
| dept_id | VARCHAR | sales CSV |
| cat_id | VARCHAR | sales CSV |
| store_id | VARCHAR | sales CSV |
| state_id | VARCHAR | sales CSV |
| date | DATE | calendar.csv |
| month | INTEGER | calendar.csv |
| year | INTEGER | calendar.csv |
| wday | INTEGER | calendar.csv (1=Sunday, 7=Saturday) |
| event_name_1 | VARCHAR | calendar.csv |
| event_type_1 | VARCHAR | calendar.csv |
| event_name_2 | VARCHAR | calendar.csv |
| event_type_2 | VARCHAR | calendar.csv |
| snap_CA | INTEGER | calendar.csv (1/0) |
| snap_TX | INTEGER | calendar.csv (1/0) |
| snap_WI | INTEGER | calendar.csv (1/0) |
| sell_price | FLOAT | sell_prices.csv |
| sales | INTEGER | sales CSV |

Total rows: ~58.3 million. File size: ~400-600 MB with zstd compression.

### 3.3 CLI Options

```
python -m pipelines.ingest --dataset m5
python -m pipelines.ingest --dataset m5 --skip-weather      # skip Open-Meteo fetch
python -m pipelines.ingest --dataset m5 --skip-validation   # skip GE checks
python -m pipelines.ingest --raw-dir /path/to/csvs          # custom CSV location
```

---

## 4. Streaming Layer (Kafka)

**Source:** `backend/pipelines/ingest/kafka_producer.py`  
**Status:** Interface defined, implementation pending

The streaming layer simulates a production environment where sales transactions
arrive in real time rather than as a static CSV. The Kafka producer replays
historical M5 data row by row as if it were live transactions.

**Kafka topics (from environment config):**

| Topic | Content | Schema |
|---|---|---|
| `sales_transactions` | Real-time sales events | `{item_id, store_id, date, sales}` |
| `inventory_updates` | Stock level changes | `{item_id, store_id, date, inventory}` |
| `external_events` | Promotions, weather alerts | `{event_type, date, store_id, payload}` |

**Infrastructure (Docker Compose):**

```
Zookeeper (port 2181) -> Kafka broker (port 9092)
```

The streaming layer feeds into the online feature store (Redis) at inference time.
For the M5 batch training pipeline, the Parquet-based offline path is used instead.

---

## 5. Feature Engineering

**Entry point:** `python -m pipelines.features`  
**Source:** `backend/pipelines/features/engineering.py`  
**Input:** `data/processed/m5_clean.parquet`  
**Output:** `data/features/m5_features.parquet`

### 5.1 Point-in-Time Correctness

Every feature uses only data from time `T-1` or earlier when predicting `T`. No future
data ever leaks into a feature that will be used at training or inference time.

In DuckDB SQL, this is enforced universally with the window frame clause:

```sql
ROWS BETWEEN N PRECEDING AND 1 PRECEDING
```

The `1 PRECEDING` ensures the current row's own sales value is excluded from every
lag and rolling computation. Without this, the model would have access to the answer
during training (target leakage), inflating training accuracy while destroying real-world performance.

### 5.2 All 23 Engineered Features

#### Lag Features (4)

Capture autocorrelation in demand — the most predictive signals in retail forecasting.

| Feature | SQL | Why |
|---|---|---|
| `lag_1` | `LAG(sales, 1) OVER (PARTITION BY item_id, store_id ORDER BY date)` | Yesterday's sales. Strong predictor due to day-to-day persistence |
| `lag_7` | `LAG(sales, 7) OVER (...)` | Same weekday last week. Captures weekly seasonality |
| `lag_14` | `LAG(sales, 14) OVER (...)` | Two weeks ago. Helps detect bi-weekly patterns |
| `lag_28` | `LAG(sales, 28) OVER (...)` | Four weeks ago. Monthly cycle anchor |

The 7/14/28 lags are particularly important because retail demand is strongly
weekly-seasonal. An item that sells 10 units every Monday will have lag_7 = 10
on every Monday, giving the model a direct weekly seasonality signal.

#### Rolling Statistics (3)

Smooth out noise and capture trend direction:

| Feature | Window | SQL aggregate |
|---|---|---|
| `rolling_7d_mean` | Last 7 days (excl. today) | `AVG(sales) OVER (...ROWS BETWEEN 7 PRECEDING AND 1 PRECEDING)` |
| `rolling_28d_mean` | Last 28 days (excl. today) | `AVG(sales) OVER (...ROWS BETWEEN 28 PRECEDING AND 1 PRECEDING)` |
| `rolling_7d_std` | Last 7 days (excl. today) | `STDDEV(sales) OVER (...ROWS BETWEEN 7 PRECEDING AND 1 PRECEDING)` |

The 7-day mean captures recent demand level. The 28-day mean captures the monthly
baseline. The ratio `rolling_7d_mean / rolling_28d_mean` (not a direct feature but
inferable by LightGBM) signals whether demand is trending up or down.

`rolling_7d_std` quantifies volatility. High-volatility items need wider prediction
intervals and the model uses this to calibrate the p10/p90 spread appropriately.

#### Calendar Features (7)

| Feature | Source | Range | Notes |
|---|---|---|---|
| `day_of_week` | `EXTRACT(DOW FROM date)` | 0–6 (0=Sunday) | Weekly seasonality |
| `week_of_year` | `EXTRACT(WEEK FROM date)` | 1–53 | Annual seasonal patterns |
| `month` | `calendar.csv` | 1–12 | Monthly seasonality |
| `year` | `calendar.csv` | 2011–2016 | Long-term trend |
| `is_weekend` | `DOW IN (0, 6)` | 0/1 | Weekend demand spike for many categories |
| `days_to_holiday` | Distance to next US public holiday | 0–365 | Pre-holiday demand surge |
| `days_after_holiday` | Distance since last US public holiday | 0–365 | Post-holiday demand drop |

**Holiday computation:**  
US federal holidays for 2011–2016 are computed using the `holidays` Python library.
A `us_holidays` table is registered in DuckDB as a Pandas DataFrame via `con.register()`.
Holiday proximity is then computed with a cross-join:

```sql
CREATE TABLE holiday_dist AS
SELECT
    d.date,
    MIN(h.holiday_date - d.date)
        FILTER (WHERE h.holiday_date >= d.date)  AS days_to_holiday,
    MIN(d.date - h.holiday_date)
        FILTER (WHERE h.holiday_date <= d.date)  AS days_after_holiday
FROM (SELECT DISTINCT date FROM m5_base) d
CROSS JOIN us_holidays h
GROUP BY d.date
```

Days where no upcoming holiday exists within the dataset are capped at 365.

#### Promotion / Price Features (3)

| Feature | Formula | Notes |
|---|---|---|
| `snap_flag` | 1 if SNAP benefits active in item's state on this date | SNAP = Supplemental Nutrition Assistance Program, causes demand spikes for FOOD items |
| `sell_price` | Weekly price from `sell_prices.csv` | Direct demand signal: lower price = higher demand |
| `price_change_pct` | `(sell_price - price_4wk_avg) / price_4wk_avg` | Relative price change vs 4-week average; captures promotional price cuts |

The 4-week price average is computed as a rolling window using only past prices:

```sql
AVG(sell_price) OVER (
    PARTITION BY item_id, store_id
    ORDER BY date
    ROWS BETWEEN 28 PRECEDING AND 1 PRECEDING
) AS price_4wk_avg
```

A negative `price_change_pct` means the item is on sale relative to its recent price,
which typically increases demand. This is one of the strongest predictors in the dataset.

#### Store Aggregate Feature (1)

| Feature | Description | Window |
|---|---|---|
| `store_sales_7d` | Total sales across ALL items in this store over the last 7 days | `SUM(store_daily_sales) OVER (PARTITION BY store_id ORDER BY date ROWS BETWEEN 7 PRECEDING AND 1 PRECEDING)` |

This captures store-level traffic patterns. A week with high foot traffic in a store
tends to lift demand for all items in that store, even items without their own
demand signal. This is a cross-SKU feature that a per-item model cannot compute.

#### Categorical Features (5 — stored as raw strings, encoded at training time)

| Feature | Values | Encoding |
|---|---|---|
| `event_name_1` | e.g. "SuperBowl", "Christmas", "" | Label-encoded to integer via pd.Categorical at train time |
| `event_type_1` | e.g. "Sporting", "Religious", "Cultural" | Label-encoded |
| `event_name_2` | Second concurrent event (usually empty) | Label-encoded |
| `event_type_2` | Second event type | Label-encoded |
| `dept_id`, `cat_id`, `state_id` | e.g. "FOODS_1", "FOODS", "CA" | Label-encoded |

Categoricals are stored as strings in the Parquet file and converted to integer codes
inside `LightGBMGlobal._prepare_xy()` at training and inference time. This keeps the
feature store flexible — no need to rebuild the Parquet when the model's encoding changes.

### 5.3 Pipeline Steps (inside `build_features()`)

```
1. Load m5_clean.parquet into DuckDB in-memory table
2. Register US holidays as DuckDB table via pandas bridge
3. Compute store_daily totals (SUM per store-date)
4. Compute store_rolling 7-day totals (window function over store_daily)
5. Compute holiday_dist for every unique calendar date (cross join)
6. Compute price_avg: 4-week rolling sell price per item-store
7. Final COPY query: join all tables, compute all lag/rolling/calendar/promo features
   -> writes m5_features.parquet (zstd compressed)
8. Write sidecar JSON metadata: feature_set_version, row_count, created_at, feature list
9. Log to MLflow if MLFLOW_TRACKING_URI is set
```

**Why compute store totals separately from the main query?**  
The window function for `store_sales_7d` partitions by store and sums ALL items.
Running this as a subquery inside the main query forces DuckDB to re-scan the 58M row
table multiple times. Pre-computing a `store_daily` aggregate table (10 stores x 1,913 days
= 19,130 rows) reduces the join cost by ~3,000x.

---

## 6. Feature Store (Redis + Parquet)

**Source:** `backend/pipelines/features/feature_store.py`

The feature store has two layers serving different latency requirements:

| Layer | Technology | Latency | Use case |
|---|---|---|---|
| Online | Redis (key-value) | ~1 ms | Inference-time single-record lookup |
| Offline | Parquet (DuckDB scan) | ~50-200 ms | Training batch loads, cache misses |

### 6.1 Key Format

```
features:{item_id}:{store_id}:{YYYY-MM-DD}
```

Example: `features:FOODS_1_001_CA_1:CA_1:2016-06-01`

Each key maps to a JSON-serialized dictionary of all 23 feature values for that
item-store-date. TTL is 24 hours — sufficient for a system running daily forecasts.

### 6.2 Lookup Flow (get_features)

```
Request for (item_id, store_id, feature_date)
        |
        v
Redis GET -> HIT? Return cached dict immediately
        |
        MISS
        v
DuckDB predicate pushdown:
  SELECT * FROM m5_features.parquet
  WHERE item_id = ? AND store_id = ? AND date = ?
        |
        v
Write result to Redis with 24h TTL
        |
        v
Return dict
```

**Batch lookup optimization (`get_features_batch`)**:

For a batch of N records, the naive approach issues N individual Redis GETs and
N individual DuckDB queries. The optimized path:

1. Single `MGET` fetching all N Redis keys in one round trip
2. Collect all cache-miss indices
3. Register a pandas DataFrame of miss records into DuckDB as a virtual table
4. Single DuckDB query with INNER JOIN against the virtual table — one scan for all misses
5. Single Redis PIPELINE writing all misses back to cache

This reduces round trips from O(N) to O(1) for both Redis and DuckDB.

### 6.3 Materialization

```python
materialize_to_redis(features_path, days_back=28)
```

Pre-loads the most recent 28 days of features into Redis in batches of 5,000 records
using a Redis pipeline (pipelined writes are ~10x faster than individual SETs).
Called after feature engineering completes to warm the cache before inference starts.

---

## 7. Data Validation

**Source:** `backend/pipelines/features/validation.py`

Two validation levels: `m5_clean.parquet` (raw ETL output) and `m5_features.parquet`
(engineered features before training).

### 7.1 Great Expectations (primary)

GE checks run on a 1% random sample drawn via DuckDB:

```sql
SELECT * FROM read_parquet('m5_clean.parquet') USING SAMPLE 1%
```

Sampling keeps RAM bounded (a 1% sample is ~580K rows instead of 58M) while providing
statistically reliable coverage for all checks.

**Expectations applied:**

| Check | Expectation | Threshold |
|---|---|---|
| No null sales | `expect_column_values_to_not_be_null("sales")` | 100% |
| Non-negative sales | `expect_column_values_to_be_between("sales", min=0)` | 100% |
| No null dates | `expect_column_values_to_not_be_null("date")` | 100% |
| No null store_id | `expect_column_values_to_not_be_null("store_id")` | 100% |
| Valid sell_price | `expect_column_values_to_be_between("sell_price", min=0, mostly=0.90)` | 90% |

The 90% threshold on `sell_price` is intentional: new items enter the dataset with
NULL prices for their first few weeks on shelf, which is expected behavior, not a data error.

### 7.2 DuckDB fallback

If GE raises an exception (e.g., package not installed), validation falls back to
direct DuckDB queries:

```sql
SELECT COUNT(*) FROM read_parquet(...) WHERE sales IS NULL
SELECT COUNT(*) FROM read_parquet(...) WHERE sales < 0
```

### 7.3 Date contiguity check

Run on the full file (not a sample) because gaps would not be statistically detectable
in a 1% sample:

```sql
WITH dates AS (SELECT DISTINCT date FROM ... ORDER BY date),
gaps AS (SELECT date, LEAD(date) OVER (ORDER BY date) AS next_date FROM dates)
SELECT COUNT(*) FROM gaps
WHERE next_date IS NOT NULL
  AND (next_date - date) > INTERVAL '1 day'
```

A non-zero result means there are calendar day gaps in the dataset. This would cause
lag features to be incorrect (lag_1 of a Monday would actually be the previous Friday's
sales value if no weekend records exist).

### 7.4 Feature validation

Before any training run, `validate_feature_parquet()` checks the engineered features:

- **Lag null check:** lag_1 through lag_28 should have no nulls (the first 28 rows of
  each series will have nulls from the window function — these are dropped during training)
- **Non-negative sales:** same as raw check
- **Date contiguity:** same as raw check

---

## 8. Machine Learning Models

All models implement the standard output schema:

```python
{
    "item_id":       str,
    "store_id":      str,
    "date":          date,
    "forecast":      float,   # point estimate (p50 for LightGBM)
    "lower_80":      float,   # 10th percentile
    "upper_80":      float,   # 90th percentile
    "model_name":    str,
    "model_version": str,
}
```

The 80% prediction interval (`lower_80` to `upper_80`) must cover at least 78% of
actual values to pass the promotion gate. A 2% tolerance is allowed for finite-sample
statistical noise (78–82% coverage is acceptable for a nominal 80% interval).

### 8.1 ARIMA Baseline

**Source:** `backend/models/baseline.py`  
**Library:** StatsForecast (Nixtla)  
**Approach:** One AutoARIMA model per store-item time series  
**Purpose:** Establishes a performance floor; any production model must beat it

**Why StatsForecast over statsmodels ARIMA?**  
StatsForecast's AutoARIMA fits 30,490 series in parallel using Rust-based computation
with `n_jobs=-1`. Statsmodels ARIMA fits one series at a time in pure Python — fitting
all 30,490 series would take hours versus minutes.

**Data format:**

```python
# unique_id encodes both item and store in one field
# StatsForecast requires: unique_id, ds (date), y (target)
unique_id = f"{item_id}|{store_id}"   # e.g. "FOODS_1_001_CA_1|CA_1"
```

**Model configuration:**

```python
AutoARIMA(
    season_length=7,   # weekly seasonality
    nmodels=10,        # tries 10 candidate ARIMA orders, picks best by AIC
    approximation=True # uses fast approximation for initial order search
)
StatsForecast(models=[...], freq="D", n_jobs=-1, verbose=False)
```

`approximation=True` uses a faster (but slightly less accurate) initial search to
find candidate ARIMA orders before fitting the selected model exactly. This is
necessary to keep fitting time tractable across 30,490 series.

**Prediction:**

```python
fc = self._sf.predict(h=28, level=[80])
# Returns columns: unique_id, ds, AutoARIMA, AutoARIMA-lo-80, AutoARIMA-hi-80
```

The `level=[80]` argument requests 80% prediction intervals. StatsForecast computes
these analytically from the ARIMA error distribution.

**Output split:**

```python
item_id, store_id = uid.split("|", 1)   # split unique_id back to components
```

### 8.2 LightGBM Global Model

**Source:** `backend/models/lightgbm_global.py`  
**Approach:** One model trained on ALL stores and ALL items simultaneously  
**Key advantage:** Cross-series learning — items with few observations benefit from
patterns learned from similar items or stores

**Why a global model?**  
The M5 dataset has many sparse series (items with frequent zero-sales days). A local
model trained on a single sparse series has very few non-zero examples to learn from.
A global model sees millions of non-zero examples across all series and can generalize
patterns (e.g., SNAP benefit effects, holiday impacts) that are shared across items.

#### Feature columns used (18 numeric + 7 categorical-encoded = 25 total)

```python
FEATURE_COLS = [
    # Lags
    "lag_1", "lag_7", "lag_14", "lag_28",
    # Rolling
    "rolling_7d_mean", "rolling_28d_mean", "rolling_7d_std",
    # Calendar
    "day_of_week", "week_of_year", "month", "year",
    "is_weekend", "days_to_holiday", "days_after_holiday",
    # Promotion
    "snap_flag", "sell_price", "price_change_pct",
    # Store aggregate
    "store_sales_7d",
    # Categoricals (label-encoded integers)
    "dept_id_enc", "cat_id_enc", "state_id_enc",
    "event_name_1_enc", "event_type_1_enc",
    "event_name_2_enc", "event_type_2_enc",
]
```

#### Categorical encoding

LightGBM accepts integer-coded categoricals natively (it can split on them like
ordinal variables or use them as one-hot internally). The encoding uses `pd.Categorical`
rather than `sklearn.LabelEncoder`:

```python
filled = df[col].fillna("__missing__").astype(str)
cats = sorted(filled.unique().tolist())    # fit on training data
df[f"{col}_enc"] = pd.Categorical(filled, categories=cats).codes
```

`pd.Categorical` assigns code `-1` to any category not seen during training. This means
inference on new items (new event types, new departments) does not crash or require
retraining the encoder — unseen categories get a sentinel value that the model treats
conservatively.

#### Three quantile boosters (p10 / p50 / p90)

Rather than training one model and using a Gaussian assumption to derive intervals
(which fails for skewed retail demand distributions), three separate models are trained
with quantile regression loss:

```python
for name, alpha in [("p10", 0.1), ("p50", 0.5), ("p90", 0.9)]:
    params = {
        **base_params,
        "objective": "quantile",
        "alpha": alpha,
    }
    self._models[name] = lgb.train(params, dtrain, num_boost_round=500)
```

**Quantile loss (pinball loss)** for quantile `alpha`:

```
L(y, f) = alpha * max(y - f, 0) + (1 - alpha) * max(f - y, 0)
```

The p10 model is penalized more heavily for under-predicting (it should be a lower bound),
while the p90 model is penalized more heavily for over-predicting (it should be an upper bound).
The result is a distribution-free prediction interval that correctly handles the
zero-inflation and right-skew common in retail demand data.

The same hyperparameters (found by Optuna tuning the p50/regression model) are reused
for p10 and p90. Joint tuning of all three quantile models would cost 3x the compute
with marginal accuracy benefit.

#### Serialization

LightGBM Booster objects cannot always be pickled reliably across versions. The save
path uses text serialization:

```python
# Save
data = {"models_str": {q: b.model_to_string() for q, b in self._models.items()}, ...}
joblib.dump(data, path)

# Load
with tempfile.NamedTemporaryFile(suffix=".txt", mode="w") as f:
    f.write(model_str)
    booster = lgb.Booster(model_file=f.name)
```

`model_to_string()` serializes the booster to LightGBM's text format. This format
is version-stable and human-readable, unlike pickle.

### 8.3 Prophet Local Model

**Source:** `backend/models/prophet_local.py`  
**Approach:** One Prophet model per store, aggregating all item sales  
**Trade-off:** Less granular than per-item, but Prophet is computationally expensive —
fitting 30,490 individual Prophet models would take days

**Why aggregate to store level?**  
Prophet is a curve-fitting model — it decomposes demand into trend + seasonality + holidays.
At the item level, many series have too much noise and too many zeros for Prophet to
identify reliable trend and seasonality components. At the store level, the aggregated
signal is smooth and has clear seasonal structure.

**Data aggregation:**

```sql
SELECT store_id, date AS ds, SUM(sales) AS y
FROM read_parquet('m5_features.parquet')
GROUP BY store_id, date
ORDER BY store_id, ds
```

**Model configuration:**

```python
Prophet(
    seasonality_mode="multiplicative",  # demand scales with trend level
    yearly_seasonality=True,            # annual patterns (holiday seasons)
    weekly_seasonality=True,            # day-of-week effects
    daily_seasonality=False,            # not needed for daily data
    interval_width=0.8,                 # request 80% prediction intervals
)
```

`multiplicative` seasonality means seasonal effects scale with the trend level.
For retail, this is more appropriate than `additive`: a store that doubles in size
also has doubled Christmas-week demand, not just the same absolute Christmas bump.

**Output item_id convention:**  
Since Prophet forecasts at store level, `item_id` is set to `"{store_id}_total"`:

```python
{
    "item_id": "CA_1_total",   # indicates store-level aggregate, not a SKU
    "store_id": "CA_1",
    ...
}
```

---

## 9. Hyperparameter Tuning

**Library:** Optuna  
**Applies to:** LightGBM global model only  
**Source:** `backend/models/lightgbm_global.py` → `tune()`

### 9.1 Search space

| Parameter | Type | Range | Log scale |
|---|---|---|---|
| `learning_rate` | float | 0.005 – 0.2 | Yes |
| `num_leaves` | int | 20 – 300 | No |
| `min_child_samples` | int | 5 – 100 | No |
| `subsample` | float | 0.5 – 1.0 | No |
| `colsample_bytree` | float | 0.5 – 1.0 | No |
| `reg_alpha` (L1) | float | 1e-8 – 10.0 | Yes |
| `reg_lambda` (L2) | float | 1e-8 – 10.0 | Yes |

Learning rate and regularization parameters are searched on a log scale because
small values (e.g., 0.001 vs 0.01) have outsized effects — a linear scale would
waste most trials in the high-value region.

### 9.2 Objective function

The objective minimizes MAPE on a 28-day validation window held out from the end
of the training set:

```python
val_start = max_date - timedelta(days=28)
tr = train_df[train_df["date"] < val_start]
va = train_df[train_df["date"] >= val_start]
```

Each trial fits a regression-objective LightGBM booster with early stopping (50 rounds)
and evaluates MAPE on the validation window:

```python
mape = mean(|actual - predicted| / max(actual, 1.0)) * 100
```

The `max(actual, 1.0)` denominator prevents division by zero on zero-sales days,
which are common in retail datasets. Without this, MAPE becomes undefined for zero-sales
records and can explode for near-zero records.

### 9.3 Sampler and reproducibility

```python
optuna.create_study(
    direction="minimize",
    sampler=optuna.samplers.TPESampler(seed=42),
)
study.optimize(objective, n_trials=50, show_progress_bar=True)
```

TPE (Tree-structured Parzen Estimator) builds a probabilistic model of the objective
function over the search space. It uses past trial results to focus subsequent trials
on promising regions, converging faster than random search.

`seed=42` ensures the TPE sampler produces the same sequence of candidate parameters
across runs, making experiments reproducible.

### 9.4 Autolog suppression during HPO

Optuna calls `lgb.train()` inside each trial. If MLflow autolog were active, each
of the 50 trials would create a separate MLflow run, polluting the experiment with
50 incomplete runs. The solution:

```python
disable_lgb_autolog()         # suppresses per-trial logging
best_params = model.tune(...)  # 50 Optuna trials
enable_lgb_autolog()          # re-enable for final training run
```

The found `best_params` are stored on the model instance and reused for all
subsequent `fit()` calls without re-running the search.

---

## 10. Backtesting & Evaluation Metrics

**Source:** `backend/models/backtesting.py`  
**Entry point:** `python -m models.backtest --model lightgbm`

### 10.1 Walk-Forward Cross-Validation

Walk-forward CV simulates real-world deployment: the model is retrained on all
data up to a cutoff date, then evaluated on the next N days. The cutoff date
moves forward in time, never backward. Train and test windows never overlap.

```
Timeline:  |-------- train --------|-- test --|
  fold 3:  | data up to T-28       | T-28 to T |   (most recent fold)
  fold 2:  | data up to T-56       | T-56 to T-28 |
  fold 1:  | data up to T-84       | T-84 to T-56 |
  fold 0:  | data up to T-112      | T-112 to T-84 |
```

Where T = `max_date` in the dataset. Each test window is 28 days (one forecast horizon).

```python
for fold in range(4):
    test_end   = max_date - timedelta(days=fold * 28)
    test_start = test_end - timedelta(days=27)
    train_df   = feature_df[feature_df["date"] < test_start]
    test_df    = feature_df[(feature_df["date"] >= test_start) &
                            (feature_df["date"] <= test_end)]

    fold_model = deepcopy(model)   # isolated copy, same hyperparams
    fold_model.fit(train_df)
    preds = fold_model.predict(test_df)
    metrics = compute_fold_metrics(preds, test_df)
```

`deepcopy(model)` before each fold ensures folds are independent. Each fold
trains from scratch without leaking information from other folds. The original
model's `best_params` are preserved through the deepcopy (Optuna is not re-run).

### 10.2 Metrics

#### MAPE (Mean Absolute Percentage Error)

```
MAPE = mean(|actual - forecast| / max(actual, 1.0)) * 100
```

Primary model accuracy metric. The `max(actual, 1.0)` denominator makes MAPE
well-defined for zero-sales observations. Reported as a percentage (lower is better).

#### RMSE (Root Mean Squared Error)

```
RMSE = sqrt(mean((actual - forecast)^2))
```

Scale-dependent metric (in units of sales). Penalizes large errors more heavily
than MAPE. Useful for comparing models on the same dataset.

#### 80% Interval Coverage

```
coverage = mean(actual >= lower_80 AND actual <= upper_80)
```

The fraction of actuals that fall inside the 80% prediction interval.
A correctly calibrated interval should achieve ~80% coverage (78–82% is acceptable).

- Coverage < 78% → intervals are too narrow; the model is overconfident
- Coverage > 82% → intervals are too wide; the model is underconfident

The minimum coverage threshold of 78% is enforced as a hard gate in the promotion
logic — a model with better MAPE but poor interval coverage is not promoted.

#### Business Cost

```
business_cost = sum(max(actual - forecast, 0) * 2.0
              +     max(forecast - actual, 0) * 0.5)
```

A domain-specific metric that reflects the asymmetric cost of forecasting errors
in retail inventory:

- **Underforecast** (stockout): costs **2.0 per unit**. The store loses a sale,
  the customer may go to a competitor, and there may be expedited replenishment costs.
- **Overforecast** (overstock): costs **0.5 per unit**. Inventory holding costs,
  potential markdowns, and storage overhead.

The 4:1 ratio (2.0 vs 0.5) reflects the industry consensus that stockouts are roughly
4x more damaging than equivalent overstock. This ratio can be adjusted to match
the business's actual cost structure.

### 10.3 Output files

After each backtest run, two files are saved to `experiments/backtest_results/`:

- `lightgbm_global_{timestamp}.json` — raw per-fold metrics in JSON format
- `lightgbm_global_{timestamp}.html` — self-contained visual HTML report with:
  - Summary cards: avg MAPE, RMSE, Coverage, Business Cost
  - Per-fold metrics table with color-coded coverage badges
  - CSS bar charts for MAPE, Coverage (with 78% target line), Business Cost

---

## 11. Model Registry (Champion / Challenger)

**Source:** `backend/models/registry.py`  
**Backend:** MLflow Model Registry

### 11.1 Stage lifecycle

```
Training run completes
        |
        v
register_challenger() -> MLflow stage: None -> Staging
        |
        v
compare_and_promote()
        |
   +----+----+
   |         |
   FAIL     PASS
   |         |
   v         v
stays in  old champion -> Archived
Staging   challenger   -> Production
```

### 11.2 Promotion criteria (all must pass)

| Criterion | Threshold | Why |
|---|---|---|
| Interval coverage | >= 78% | Non-negotiable; a model with poor intervals is unreliable for safety-stock decisions |
| MAPE improvement | >= 2% relative improvement over champion | Prevents promotion of statistically equivalent models; small improvements may be noise |
| First model | Auto-promote | No champion to compare against |

**Relative MAPE improvement:**

```python
relative_improvement = (champion_mape - challenger_mape) / max(champion_mape, 1e-9)
```

A challenger with MAPE 9.8% beating a champion at 10.0% has:
`(10.0 - 9.8) / 10.0 = 0.02 = 2%` — exactly at the threshold.

### 11.3 Rollback

```python
registry.rollback(model_name="lightgbm_global", reason="severe MAPE degradation in CA stores")
```

Rollback:
1. Queries all Archived versions for the model
2. Finds the most recently archived version (by version number)
3. Demotes the current Production version to Archived
4. Promotes the previous version back to Production

This is an O(1) operation in the registry — no retraining required.

---

## 12. Agent Architecture (LangGraph)

**Source:** `backend/agents/`  
**Framework:** LangGraph (StateGraph)  
**LLM:** gpt-4o-mini (diagnosis + decision), temperature=0

### 12.1 State machine

```
[Entry]
  MonitoringNode
    - Check circuit breaker state
    - Compute current MAPE vs baseline MAPE
    - Run Evidently drift report (PSI score per feature)
    |
    +-- drift_detected=False -> END
    |
    +-- drift_detected=True
    v
  DiagnosisNode
    - Call gpt-4o-mini with drift metrics as context
    - Parse JSON response: {root_cause, confidence, rationale}
    - Root causes: PROMOTION_EFFECT | SEASONALITY_SHIFT | GRADUAL_DRIFT
                   EXTERNAL_SHOCK | DATA_QUALITY | NEW_PRODUCT
    v
  DecisionNode
    - Call gpt-4o-mini with root_cause as context
    - Determine recommended action
    - EXTERNAL_SHOCK or DATA_QUALITY -> requires_human_review=True
    - Circuit breaker open -> requires_human_review=True
    |
    +-- requires_human_review=True -> END (item queued in review table)
    |
    +-- requires_human_review=False
    v
  TrainingNode
    - Retrain model per recommended_action
    - Log MLflow run with required tags
    - Store new model_run_id in state
    v
  EvaluationNode
    - Compare challenger vs champion on 4 promotion criteria
    - Promote if all criteria pass
    - Record success/failure to circuit breaker
    v
  [END]
```

### 12.2 AgentState (JSON-serializable TypedDict)

```python
class AgentState(TypedDict):
    # Trigger
    store_id: str
    item_id: str
    trigger: str             # "scheduled" | "manual" | "drift_alert"

    # Monitoring
    mape_current: Optional[float]
    drift_detected: bool
    drift_type: Optional[str]
    psi_score: Optional[float]

    # Diagnosis
    root_cause: Optional[str]
    diagnosis_confidence: Optional[float]
    diagnosis_rationale: Optional[str]

    # Decision
    recommended_action: Optional[str]
    requires_human_review: bool

    # Training
    new_model_run_id: Optional[str]
    new_model_mape: Optional[float]

    # Evaluation
    promoted: bool
    mape_improvement: Optional[float]

    # Safety
    circuit_breaker_open: bool
    openai_tokens_used: int
    error: Optional[str]
```

All fields are JSON-serializable (no DataFrames, no numpy arrays). LangGraph's
`MemorySaver` checkpointer cannot serialize pandas/numpy objects; all numerical data
is stored as plain Python floats or ints.

### 12.3 Root cause taxonomy

| Root cause | Trigger | Recommended action |
|---|---|---|
| `PROMOTION_EFFECT` | Sales spike not explained by features | Add promo feature, retrain with wider window |
| `SEASONALITY_SHIFT` | Seasonal pattern changed vs prior year | Rolling window retrain (use recent 12 months only) |
| `GRADUAL_DRIFT` | Slow PSI increase (0.1–0.2) | Incremental update — retrain on recent data without full refit |
| `EXTERNAL_SHOCK` | Sudden unexplained spike/drop, PSI > 0.2 | Flag for human review (cannot be diagnosed autonomously) |
| `DATA_QUALITY` | Missing values, impossible values detected | Halt and alert — do NOT retrain on corrupt data |
| `NEW_PRODUCT` | Item has fewer than 28 days of history | Use embedding similarity to cold-start from similar items |

### 12.4 Circuit breaker

The circuit breaker prevents autonomous retraining from going into a failure loop.

```
Three consecutive autonomous retrains that fail to improve MAPE
        |
        v
circuit_breaker_open = True
        |
        v
All new monitoring alerts -> requires_human_review = True
        |
PLANNER role only can reset via:
POST /api/v1/agents/circuit-breaker/reset
```

State is persisted in the `circuit_breaker_state` PostgreSQL table. This ensures
the circuit breaker survives process restarts — it is not an in-memory flag.

### 12.5 LLM configuration

All agent LLM calls use:
- `temperature=0` — deterministic outputs; classification tasks do not benefit from creativity
- `max_tokens=1000` — sufficient for a JSON diagnosis response; prevents runaway token usage
- `tenacity` retry decorator: 3 attempts, exponential backoff (2–10 seconds)
- Token usage logged to MLflow on every call for cost tracking

---

## 13. MLflow Experiment Tracking

**Source:** `backend/models/mlflow_utils.py`  
**Server:** Self-hosted MLflow at `http://localhost:5001`

### 13.1 Required tags on every run

Defined in `mlflow_utils.REQUIRED_TAGS`:

```python
REQUIRED_TAGS = {
    "dataset_version":      "m5_v1",
    "feature_set_version":  "v1",
}
```

Combined with per-run tags in every `mlflow.set_tags()` call:

```python
mlflow.set_tags({
    **REQUIRED_TAGS,
    "model_type":     "lightgbm_global",
    "training_mode":  "full",
    "triggered_by":   "manual",
})
```

The three required tags enable filtering experiments by data version:
`mlflow runs search --filter "tags.dataset_version = 'm5_v1'"`.

### 13.2 LightGBM autolog

`mlflow.lightgbm.autolog()` is enabled for the final training run only:

```python
enable_lgb_autolog()             # sets log_models=False, silent=True
mlflow.set_experiment(name)
with mlflow.start_run() as run:
    mlflow.set_tags({...})
    model.fit(train_df)          # lgb.train() calls auto-log into THIS run
    mlflow.log_metrics({...})    # our custom holdout metrics
```

`log_models=False` is set because we save the model as a custom joblib artifact
(preserving our booster text serialization format). Autolog would otherwise create a
duplicate LightGBM-native format model that the registry cannot load.

### 13.3 What autolog captures automatically

When `mlflow.lightgbm.autolog()` is active and `lgb.train()` runs:

- All hyperparameters passed to `lgb.train()` (learning_rate, num_leaves, etc.)
- Per-iteration training metric (best validation MAPE at early-stopping cutoff)
- Number of boosting rounds used
- Feature importance scores

### 13.4 Manually logged metrics (holdout evaluation)

| Metric | Description |
|---|---|
| `mape` | Holdout MAPE (%) on last 28 days |
| `rmse` | Holdout RMSE |
| `coverage` | 80% interval coverage on holdout |
| `business_cost` | Holdout business cost (stockout penalty formula) |

For backtest runs (via `python -m models.backtest`):

| Metric | Description |
|---|---|
| `bt_avg_mape` | Average MAPE across 4 folds |
| `bt_avg_coverage` | Average coverage across 4 folds |
| `bt_fold{N}_mape` | Per-fold MAPE for fold N |
| `bt_fold{N}_coverage` | Per-fold coverage for fold N |

---

## 14. Pipeline Orchestration (Prefect)

**Source:** `backend/pipelines/prefect_flows.py`  
**Status:** Flow structure defined; deployment and task implementations pending

```python
@flow(name="demand-iq-hourly-monitor")
def hourly_monitor_flow():
    ingest_task()     # load latest data -> Kafka
    feature_task()    # recompute features -> validate -> materialize Redis
    monitoring_task() # invoke agent graph for all active store-item pairs
```

The scheduled flow runs every 60 minutes in production. At this cadence:
- Fresh sales data is ingested from the Kafka topic
- Features are recomputed for the new day's data
- The monitoring agent runs on all active series, triggering retraining if drift is detected

**Deploy with Prefect:**

```bash
prefect deployment build pipelines/prefect_flows.py:hourly_monitor_flow \
    --name production \
    --interval 3600
prefect deployment apply hourly_monitor_flow-deployment.yaml
prefect agent start --work-queue default
```

---

## 15. Running the Full Pipeline

**Prerequisites:** Docker services running (`make up`), M5 CSVs downloaded to `data/raw/m5/`

### Step 1: Ingest M5 data

```bash
cd backend
python -m pipelines.ingest --dataset m5
# Outputs: data/processed/m5_clean.parquet (~400 MB)
#          data/processed/weather.parquet  (~2 MB)
```

Flags:
- `--skip-weather` — skip Open-Meteo API calls (use if already fetched)
- `--skip-validation` — skip Great Expectations checks (faster, not recommended)

### Step 2: Build feature Parquet

```bash
python -m pipelines.features
# Outputs: data/features/m5_features.parquet   (~600 MB)
#          data/features/m5_features_meta.json
```

### Step 3: Warm Redis feature cache

```python
from pipelines.features.feature_store import materialize_to_redis
materialize_to_redis(days_back=28)   # preloads last 28 days -> Redis
```

### Step 4: Train LightGBM model

```bash
python -m models.train --model lightgbm --experiment phase3-baseline
# Options:
#   --n-trials 50       run Optuna HPO (slow, ~2 hours)
#   --n-trials 0        skip HPO, use default params (fast, ~15 min)
#   --skip-backtest     skip 4-fold CV (saves ~1 hour)
#   --skip-register     skip MLflow Model Registry step
```

### Step 5: Run walk-forward backtest

```bash
python -m models.backtest --model lightgbm --experiment phase3-baseline
# Outputs: experiments/backtest_results/lightgbm_global_{ts}.json
#          experiments/backtest_results/lightgbm_global_{ts}.html
```

### Step 6: Train baseline models (optional, for comparison)

```bash
python -m models.train --model arima --experiment phase3-baseline
python -m models.train --model prophet --experiment phase3-baseline
```

### Step 7: View results in MLflow UI

```
http://localhost:5001
```

Filter runs by `tags.model_type = 'lightgbm_global'` and compare MAPE,
coverage, and business cost across experiments.
