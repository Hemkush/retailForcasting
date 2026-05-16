"""Feature engineering via DuckDB SQL.

Reads data/processed/m5_clean.parquet and produces
data/features/m5_features.parquet with:
  - Lag features:     t-1, t-7, t-14, t-28 sales
  - Rolling stats:    7-day mean/std, 28-day mean  (per item-store)
  - Calendar:         day_of_week, week_of_year, month, is_weekend,
                      days_to_holiday, days_after_holiday
  - Promotion:        snap_flag, price_change_pct vs 4-week avg
  - Store aggregate:  store total sales last 7 days

All windows use ROWS BETWEEN N PRECEDING AND 1 PRECEDING — today's value
is never included in any feature, guaranteeing point-in-time correctness.
"""

import json
import logging
from datetime import datetime
from pathlib import Path

import duckdb

logger = logging.getLogger(__name__)

CLEAN_PATH = Path("data/processed/m5_clean.parquet")
FEATURES_PATH = Path("data/features/m5_features.parquet")
META_PATH = Path("data/features/m5_features_meta.json")
FEATURE_SET_VERSION = "v1"

# M5 dataset spans 2011-01-29 → 2016-06-19  (evaluation set end)
_M5_YEARS = range(2011, 2017)


# ── Holiday table ────────────────────────────────────────────────────────────

def _register_holidays(con: duckdb.DuckDBPyConnection) -> None:
    """Create the us_holidays table in DuckDB from the Python holidays library."""
    try:
        import holidays as hol_lib
    except ImportError as exc:
        raise ImportError(
            "Install the 'holidays' package: pip install holidays"
        ) from exc

    import pandas as pd

    us = hol_lib.US(years=list(_M5_YEARS))
    holiday_df = pd.DataFrame({"holiday_date": sorted(us.keys())})
    holiday_df["holiday_date"] = pd.to_datetime(holiday_df["holiday_date"])

    con.register("_holiday_df", holiday_df)
    con.execute("""
        CREATE OR REPLACE TABLE us_holidays AS
        SELECT holiday_date::DATE AS holiday_date FROM _holiday_df
    """)
    logger.info("Registered %d US holidays (2011-2016)", len(holiday_df))


# ── Main pipeline ────────────────────────────────────────────────────────────

def build_features(
    clean_path: Path = CLEAN_PATH,
    features_path: Path = FEATURES_PATH,
    stores: list | None = None,
) -> Path:
    """Build feature Parquet from m5_clean.parquet using DuckDB SQL.

    Args:
        stores: Optional list of store_id values to include (e.g. ["CA_1","CA_2"]).
                None means all 10 stores (full dataset).

    Returns the path to the written feature file.
    """
    clean_path_s = str(clean_path).replace("\\", "/")
    features_path_s = str(features_path).replace("\\", "/")

    if not clean_path.exists():
        raise FileNotFoundError(
            f"Clean M5 Parquet not found: {clean_path}\n"
            "Run:  python -m pipelines.ingest --dataset m5"
        )

    features_path.parent.mkdir(parents=True, exist_ok=True)

    con = duckdb.connect()

    # ── 1. Load base table ───────────────────────────────────────────────────
    if stores:
        store_list = ", ".join(f"'{s}'" for s in stores)
        store_filter = f"WHERE store_id IN ({store_list})"
        logger.info("Loading %s — stores: %s", clean_path, stores)
    else:
        store_filter = ""
        logger.info("Loading %s into DuckDB base table…", clean_path)

    con.execute(f"""
        CREATE TABLE m5_base AS
        SELECT * FROM read_parquet('{clean_path_s}') {store_filter}
    """)

    # ── 2. US holiday table ──────────────────────────────────────────────────
    _register_holidays(con)

    # ── 3. Store-level daily totals ──────────────────────────────────────────
    logger.info("Computing store daily sales totals…")
    con.execute("""
        CREATE TABLE store_daily AS
        SELECT store_id, date, SUM(sales) AS store_daily_sales
        FROM m5_base
        GROUP BY store_id, date
    """)

    # ── 4. Rolling 7-day store aggregate (point-in-time: 1 PRECEDING) ────────
    con.execute("""
        CREATE TABLE store_rolling AS
        SELECT
            store_id,
            date,
            SUM(store_daily_sales) OVER (
                PARTITION BY store_id
                ORDER BY date
                ROWS BETWEEN 7 PRECEDING AND 1 PRECEDING
            ) AS store_sales_7d
        FROM store_daily
    """)

    # ── 5. Holiday proximity for every unique calendar date ──────────────────
    logger.info("Computing holiday proximity…")
    con.execute("""
        CREATE TABLE holiday_dist AS
        SELECT
            d.date,
            MIN(h.holiday_date - d.date)
                FILTER (WHERE h.holiday_date >= d.date)   AS days_to_holiday,
            MIN(d.date - h.holiday_date)
                FILTER (WHERE h.holiday_date <= d.date)   AS days_after_holiday
        FROM (SELECT DISTINCT date FROM m5_base) d
        CROSS JOIN us_holidays h
        GROUP BY d.date
    """)

    # ── 6. Item-level price 4-week average (uses only past prices) ───────────
    logger.info("Computing item price moving averages…")
    con.execute("""
        CREATE TABLE price_avg AS
        SELECT
            item_id, store_id, date,
            sell_price,
            AVG(sell_price) OVER (
                PARTITION BY item_id, store_id
                ORDER BY date
                ROWS BETWEEN 28 PRECEDING AND 1 PRECEDING
            ) AS price_4wk_avg
        FROM m5_base
    """)

    # ── 7. Final feature query → Parquet ─────────────────────────────────────
    logger.info("Writing feature Parquet (this is the slow step)…")
    con.execute(f"""
        COPY (
            SELECT
                b.item_id,
                b.store_id,
                b.dept_id,
                b.cat_id,
                b.state_id,
                b.date,
                b.sales,

                -- ── Lag features ────────────────────────────────────────────
                LAG(b.sales,  1) OVER (
                    PARTITION BY b.item_id, b.store_id ORDER BY b.date
                )                                                   AS lag_1,
                LAG(b.sales,  7) OVER (
                    PARTITION BY b.item_id, b.store_id ORDER BY b.date
                )                                                   AS lag_7,
                LAG(b.sales, 14) OVER (
                    PARTITION BY b.item_id, b.store_id ORDER BY b.date
                )                                                   AS lag_14,
                LAG(b.sales, 28) OVER (
                    PARTITION BY b.item_id, b.store_id ORDER BY b.date
                )                                                   AS lag_28,

                -- ── Rolling stats (exclude current row → point-in-time) ─────
                AVG(b.sales) OVER (
                    PARTITION BY b.item_id, b.store_id ORDER BY b.date
                    ROWS BETWEEN 7 PRECEDING AND 1 PRECEDING
                )                                                   AS rolling_7d_mean,
                AVG(b.sales) OVER (
                    PARTITION BY b.item_id, b.store_id ORDER BY b.date
                    ROWS BETWEEN 28 PRECEDING AND 1 PRECEDING
                )                                                   AS rolling_28d_mean,
                STDDEV(b.sales) OVER (
                    PARTITION BY b.item_id, b.store_id ORDER BY b.date
                    ROWS BETWEEN 7 PRECEDING AND 1 PRECEDING
                )                                                   AS rolling_7d_std,

                -- ── Calendar features ────────────────────────────────────────
                EXTRACT(DOW  FROM b.date)::INTEGER                  AS day_of_week,
                EXTRACT(WEEK FROM b.date)::INTEGER                  AS week_of_year,
                b.month,
                b.year,
                CASE WHEN EXTRACT(DOW FROM b.date) IN (0, 6)
                     THEN 1 ELSE 0 END                              AS is_weekend,
                COALESCE(hd.days_to_holiday,   365)                 AS days_to_holiday,
                COALESCE(hd.days_after_holiday, 365)                AS days_after_holiday,

                -- ── Promotion features ───────────────────────────────────────
                CASE b.state_id
                    WHEN 'CA' THEN b.snap_CA
                    WHEN 'TX' THEN b.snap_TX
                    WHEN 'WI' THEN b.snap_WI
                    ELSE 0
                END                                                 AS snap_flag,
                p.sell_price,
                (p.sell_price - p.price_4wk_avg)
                    / NULLIF(p.price_4wk_avg, 0)                   AS price_change_pct,
                b.event_name_1,
                b.event_type_1,
                b.event_name_2,
                b.event_type_2,

                -- ── Store aggregate (rolling 7-day total across all items) ───
                sr.store_sales_7d

            FROM m5_base          b
            LEFT JOIN price_avg      p  ON  b.item_id  = p.item_id
                                        AND b.store_id  = p.store_id
                                        AND b.date      = p.date
            LEFT JOIN store_rolling  sr ON  b.store_id  = sr.store_id
                                        AND b.date      = sr.date
            LEFT JOIN holiday_dist   hd ON  b.date      = hd.date
            ORDER BY b.store_id, b.item_id, b.date
        ) TO '{features_path_s}' (FORMAT PARQUET, COMPRESSION 'zstd')
    """)

    row_count = con.execute(
        f"SELECT COUNT(*) FROM read_parquet('{features_path_s}')"
    ).fetchone()[0]
    con.close()

    logger.info(
        "Feature Parquet written: %s rows → %s",
        f"{row_count:,}", features_path,
    )

    # ── 8. Write sidecar metadata ─────────────────────────────────────────────
    META_PATH.parent.mkdir(parents=True, exist_ok=True)
    META_PATH.write_text(json.dumps({
        "feature_set_version": FEATURE_SET_VERSION,
        "row_count": row_count,
        "created_at": datetime.utcnow().isoformat() + "Z",
        "source": str(clean_path),
        "features": [
            "lag_1", "lag_7", "lag_14", "lag_28",
            "rolling_7d_mean", "rolling_28d_mean", "rolling_7d_std",
            "day_of_week", "week_of_year", "month", "year", "is_weekend",
            "days_to_holiday", "days_after_holiday",
            "snap_flag", "sell_price", "price_change_pct",
            "event_name_1", "event_type_1", "event_name_2", "event_type_2",
            "store_sales_7d",
        ],
    }, indent=2))

    _try_log_mlflow(row_count)
    return features_path


def _try_log_mlflow(row_count: int) -> None:
    """Log feature engineering run to MLflow if available and configured."""
    try:
        import mlflow
        import os
        if not os.getenv("MLFLOW_TRACKING_URI"):
            return
        with mlflow.start_run(run_name="feature_engineering"):
            mlflow.set_tags({
                "feature_set_version": FEATURE_SET_VERSION,
                "dataset_version": "m5_v1",
                "triggered_by": "pipeline",
            })
            mlflow.log_metric("feature_row_count", row_count)
        logger.info("MLflow run logged (feature_set_version=%s)", FEATURE_SET_VERSION)
    except Exception as exc:
        logger.debug("MLflow logging skipped: %s", exc)


if __name__ == "__main__":
    import argparse

    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    ap = argparse.ArgumentParser(description="Build M5 feature Parquet")
    ap.add_argument(
        "--stores",
        default="",
        help="Comma-separated store IDs to include, e.g. CA_1,CA_2 (default: all 10)",
    )
    ap.add_argument(
        "--features-path",
        default=str(FEATURES_PATH),
        help="Output path for feature Parquet",
    )
    cli = ap.parse_args()
    selected_stores = [s.strip() for s in cli.stores.split(",") if s.strip()] or None
    build_features(
        features_path=Path(cli.features_path),
        stores=selected_stores,
    )
