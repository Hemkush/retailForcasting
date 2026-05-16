"""M5 dataset loader using DuckDB — converts CSV files to Parquet."""

import logging
from pathlib import Path
from typing import Dict, List, Optional

import duckdb

logger = logging.getLogger(__name__)

RAW_DIR = Path("data/raw/m5")
PROCESSED_DIR = Path("data/processed")

_META_COLS = {"id", "item_id", "dept_id", "cat_id", "store_id", "state_id"}


def _sql_in(values: List[str]) -> str:
    """Return a SQL IN clause string, e.g. ('CA_1','TX_1')."""
    return "(" + ", ".join(f"'{v}'" for v in values) + ")"


def _build_where(store_dept_map: Dict[str, List[str]]) -> str:
    """Build a WHERE clause for a per-store department filter.

    Produces:
        WHERE (store_id = 'CA_1' AND dept_id IN ('FOODS_1','FOODS_2','FOODS_3'))
           OR (store_id = 'TX_1' AND dept_id IN ('HOUSEHOLD_1','HOUSEHOLD_2'))
    """
    conditions = []
    for store, depts in store_dept_map.items():
        if depts:
            conditions.append(
                f"(store_id = '{store}' AND dept_id IN {_sql_in(depts)})"
            )
        else:
            conditions.append(f"store_id = '{store}'")
    return "WHERE " + " OR ".join(conditions)


def load_m5_to_parquet(
    raw_dir: Path = RAW_DIR,
    processed_dir: Path = PROCESSED_DIR,
    store_dept_map: Optional[Dict[str, List[str]]] = None,
) -> Path:
    """Read M5 CSVs with DuckDB, pivot sales to long format, join calendar + prices.

    Source files expected in raw_dir/:
      - sales_train_evaluation.csv  (wide: 30,490 rows x ~1,920 day columns)
      - calendar.csv                (day-code -> date, events, SNAP flags)
      - sell_prices.csv             (store, item, week -> sell_price)

    Args:
        store_dept_map: Per-store department filter. Keys are store_ids, values are
            lists of dept_ids to include for that store. An empty list means all
            departments for that store. None means all stores and all departments.

            Example:
                {
                    "CA_1": ["FOODS_1", "FOODS_2", "FOODS_3"],
                    "TX_1": ["HOUSEHOLD_1", "HOUSEHOLD_2"],
                }

    Returns path to output Parquet file.
    """
    processed_dir.mkdir(parents=True, exist_ok=True)
    out_path = processed_dir / "m5_clean.parquet"

    if store_dept_map:
        where_clause = _build_where(store_dept_map)
        for store, depts in store_dept_map.items():
            dept_str = ", ".join(depts) if depts else "ALL"
            logger.info("  %s → %s", store, dept_str)
    else:
        where_clause = ""
        logger.info("No subset filter — loading all stores and departments")

    sales_csv = raw_dir / "sales_train_evaluation.csv"
    calendar_csv = raw_dir / "calendar.csv"
    prices_csv = raw_dir / "sell_prices.csv"

    for f in [sales_csv, calendar_csv, prices_csv]:
        if not f.exists():
            raise FileNotFoundError(
                f"M5 source file missing: {f}\n"
                "Download from: https://www.kaggle.com/competitions/m5-forecasting-accuracy/data"
            )

    # Normalise paths to forward slashes — DuckDB on Windows needs this
    sales_str = str(sales_csv).replace("\\", "/")
    calendar_str = str(calendar_csv).replace("\\", "/")
    prices_str = str(prices_csv).replace("\\", "/")
    out_str = str(out_path).replace("\\", "/")

    con = duckdb.connect()

    # ── Step 1: Discover day columns dynamically ──────────────────────────────
    logger.info("Reading column names from sales CSV…")
    cursor = con.execute(
        f"SELECT * FROM read_csv_auto('{sales_str}', header=true) LIMIT 0"
    )
    all_cols = [desc[0] for desc in cursor.description]
    day_cols = [c for c in all_cols if c not in _META_COLS]
    day_cols_sql = ", ".join(f'"{c}"' for c in day_cols)
    logger.info("Found %d day columns (d_1 … %s)", len(day_cols), day_cols[-1])

    # ── Step 2: Load wide sales table (apply filter here — before the expensive
    #           unpivot — so discarded rows never enter memory) ─────────────────
    logger.info("Loading sales CSV into DuckDB (this may take a minute)…")
    con.execute(f"""
        CREATE OR REPLACE TABLE sales_wide AS
        SELECT * FROM read_csv_auto('{sales_str}', header=true)
        {where_clause}
    """)

    # ── Step 3: Unpivot wide -> long ──────────────────────────────────────────
    logger.info("Unpivoting %d day columns to long format…", len(day_cols))
    con.execute(f"""
        CREATE OR REPLACE TABLE sales_long AS
        UNPIVOT sales_wide
        ON {day_cols_sql}
        INTO NAME d_col VALUE sales
    """)
    con.execute("DROP TABLE sales_wide")

    # ── Step 4: Load calendar ─────────────────────────────────────────────────
    logger.info("Loading calendar…")
    con.execute(f"""
        CREATE OR REPLACE TABLE calendar AS
        SELECT
            d                          AS d_col,
            date::DATE                 AS date,
            wm_yr_wk,
            CAST(month  AS INTEGER)    AS month,
            CAST(year   AS INTEGER)    AS year,
            CAST(wday   AS INTEGER)    AS wday,
            COALESCE(event_name_1, '') AS event_name_1,
            COALESCE(event_type_1, '') AS event_type_1,
            COALESCE(event_name_2, '') AS event_name_2,
            COALESCE(event_type_2, '') AS event_type_2,
            CAST(snap_CA AS INTEGER)   AS snap_CA,
            CAST(snap_TX AS INTEGER)   AS snap_TX,
            CAST(snap_WI AS INTEGER)   AS snap_WI
        FROM read_csv_auto('{calendar_str}', header=true)
    """)

    # ── Step 5: Load sell prices ──────────────────────────────────────────────
    logger.info("Loading sell prices…")
    con.execute(f"""
        CREATE OR REPLACE TABLE sell_prices AS
        SELECT store_id, item_id, wm_yr_wk, sell_price
        FROM read_csv_auto('{prices_str}', header=true)
    """)

    # ── Step 6: Join and write Parquet ────────────────────────────────────────
    logger.info("Joining tables and writing Parquet (zstd compressed)…")
    con.execute(f"""
        COPY (
            SELECT
                s.id,
                s.item_id,
                s.dept_id,
                s.cat_id,
                s.store_id,
                s.state_id,
                c.date,
                c.month,
                c.year,
                c.wday,
                c.event_name_1,
                c.event_type_1,
                c.event_name_2,
                c.event_type_2,
                c.snap_CA,
                c.snap_TX,
                c.snap_WI,
                p.sell_price,
                CAST(s.sales AS INTEGER) AS sales
            FROM sales_long   s
            INNER JOIN calendar    c ON s.d_col    = c.d_col
            LEFT  JOIN sell_prices p
                   ON  s.store_id = p.store_id
                   AND s.item_id  = p.item_id
                   AND c.wm_yr_wk = p.wm_yr_wk
            ORDER BY s.store_id, s.item_id, c.date
        ) TO '{out_str}' (FORMAT PARQUET, COMPRESSION 'zstd')
    """)

    row_count = con.execute(
        f"SELECT COUNT(*) FROM read_parquet('{out_str}')"
    ).fetchone()[0]
    logger.info("Done. Wrote %s rows → %s", f"{row_count:,}", out_path)
    con.close()
    return out_path


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    load_m5_to_parquet()
