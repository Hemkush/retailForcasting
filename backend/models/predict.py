"""Generate forecasts from trained LightGBM and write to model_forecasts table.

Usage:
    python -m models.predict                      # all store-items in feature Parquet
    python -m models.predict --stores CA_1,TX_1   # limit to specific stores
    python -m models.predict --horizon 28         # number of future days (default 28)
"""

import argparse
import asyncio
import logging
from datetime import date, timedelta
from pathlib import Path

import asyncpg
import duckdb
import numpy as np
import pandas as pd

logger = logging.getLogger(__name__)

FEATURES_PATH = Path("data/features/m5_features.parquet")


# ── Model loading ─────────────────────────────────────────────────────────────

def _load_model():
    """Load champion LightGBM from MLflow, falling back to mlruns/ directory scan."""
    from models.lightgbm_global import LightGBMGlobal
    import glob, os, tempfile

    try:
        import mlflow

        tracking_uri = os.environ.get("MLFLOW_TRACKING_URI", "./mlruns")
        mlflow.set_tracking_uri(tracking_uri)

        from models.registry import ModelRegistry

        registry = ModelRegistry()
        champion = registry.get_champion("lightgbm_global")
        if champion and champion.get("run_id"):
            client = mlflow.tracking.MlflowClient()
            with tempfile.TemporaryDirectory() as tmpdir:
                local_path = client.download_artifacts(
                    champion["run_id"], "model/lightgbm_global.joblib", tmpdir
                )
                model = LightGBMGlobal()
                model.load(local_path)
                logger.info("Loaded champion model (run_id=%s)", champion["run_id"])
                return model
    except Exception as exc:
        logger.warning("MLflow champion load failed (%s) — scanning mlruns/", exc)

    # Fallback: latest joblib in mlruns/
    candidates = sorted(
        glob.glob("mlruns/**/lightgbm_global.joblib", recursive=True),
        key=lambda p: Path(p).stat().st_mtime,
    )
    if candidates:
        model = LightGBMGlobal()
        model.load(candidates[-1])
        logger.info("Loaded model from %s", candidates[-1])
        return model

    raise FileNotFoundError(
        "No trained LightGBM model found. "
        "Run: python -m models.train --model lightgbm"
    )


# ── Feature loading ───────────────────────────────────────────────────────────

def _load_history(
    stores: list[str] | None,
    items: list[str] | None = None,
    max_items: int = 0,
    n_history: int = 28,
) -> pd.DataFrame:
    """Load the last n_history rows per store-item from the feature Parquet.

    Returns a DataFrame sorted by store_id, item_id, date (ascending).
    We need n_history rows to seed the rolling lag/rolling-stat buffer.
    """
    if not FEATURES_PATH.exists():
        raise FileNotFoundError(
            f"Feature Parquet not found: {FEATURES_PATH}\n"
            "Run: python -m pipelines.features"
        )

    path_s = str(FEATURES_PATH).replace("\\", "/")
    con = duckdb.connect()

    filters = ""
    if stores:
        store_list = ", ".join(f"'{s}'" for s in stores)
        filters += f"AND store_id IN ({store_list})"
    if items:
        item_list = ", ".join(f"'{i}'" for i in items)
        filters += f" AND item_id IN ({item_list})"

    # First apply max_items cap on distinct store-item pairs
    item_cap = ""
    if max_items > 0:
        item_cap = f"""
            WITH capped AS (
                SELECT DISTINCT store_id, item_id
                FROM read_parquet('{path_s}')
                WHERE 1=1 {filters}
                LIMIT {max_items}
            )
        """
        filters += f" AND (store_id, item_id) IN (SELECT store_id, item_id FROM capped)"

    df = con.execute(f"""
        SELECT * FROM (
            SELECT
                *,
                ROW_NUMBER() OVER (
                    PARTITION BY store_id, item_id
                    ORDER BY date DESC
                ) AS _rn
            FROM read_parquet('{path_s}')
            WHERE 1=1 {filters}
        ) t
        WHERE _rn <= {n_history}
        ORDER BY store_id, item_id, date ASC
    """).fetchdf()
    con.close()

    df = df.drop(columns=["_rn"], errors="ignore")
    df["date"] = pd.to_datetime(df["date"])
    logger.info(
        "Loaded %d history rows across %d store-items (last %d days each)",
        len(df),
        df.groupby(["store_id", "item_id"]).ngroups,
        n_history,
    )
    return df


# ── Holiday helper ────────────────────────────────────────────────────────────

def _build_holiday_set(years) -> set:
    try:
        import holidays as hol_lib
        return set(hol_lib.US(years=list(years)).keys())
    except ImportError:
        return set()


def _holiday_proximity(forecast_dt: pd.Timestamp, us_holidays: set):
    days_to = 365
    days_after = 365
    for h in us_holidays:
        h_ts = pd.Timestamp(h)
        diff = (h_ts - forecast_dt).days
        if diff >= 0:
            days_to = min(days_to, diff)
        elif diff < 0:
            days_after = min(days_after, -diff)
    return days_to, days_after


# ── Recursive forecast generation ─────────────────────────────────────────────

def _generate_forecast_rows(model, history_df: pd.DataFrame, horizon: int) -> list[dict]:
    """Recursive multi-step forecasting — each day's prediction feeds into the
    next day's lag and rolling features, producing a realistic non-flat forecast.
    """
    today = date.today()
    forecast_years = range(today.year, today.year + 2)
    us_holidays = _build_holiday_set(forecast_years)

    all_rows = []

    for (store_id, item_id), grp in history_df.groupby(["store_id", "item_id"]):
        grp = grp.sort_values("date").reset_index(drop=True)
        last_row = grp.iloc[-1]

        # Seed the sales buffer with the last 28 actual sales values
        sales_buffer = list(grp["sales"].fillna(0).values[-28:])

        # Fixed categorical / contextual values from the last historical row
        dept_id   = last_row.get("dept_id",   "")
        cat_id    = last_row.get("cat_id",    "")
        state_id  = last_row.get("state_id",  "")
        sell_price       = float(last_row.get("sell_price",   0) or 0)
        store_sales_7d   = float(last_row.get("store_sales_7d", 0) or 0)
        snap_flag        = float(last_row.get("snap_flag",    0) or 0)

        for offset in range(1, horizon + 1):
            forecast_date = today + timedelta(days=offset)
            forecast_ts   = pd.Timestamp(forecast_date)

            # ── Lag features from rolling buffer ─────────────────────────────
            buf = sales_buffer
            lag_1  = buf[-1]  if len(buf) >= 1  else 0.0
            lag_7  = buf[-7]  if len(buf) >= 7  else lag_1
            lag_14 = buf[-14] if len(buf) >= 14 else lag_1
            lag_28 = buf[-28] if len(buf) >= 28 else lag_1

            # ── Rolling statistics ────────────────────────────────────────────
            r7  = buf[-7:]  if len(buf) >= 7  else buf
            r28 = buf[-28:] if len(buf) >= 28 else buf
            rolling_7d_mean  = float(np.mean(r7))   if r7  else 0.0
            rolling_28d_mean = float(np.mean(r28))  if r28 else 0.0
            rolling_7d_std   = float(np.std(r7))    if len(r7) > 1 else 0.0

            # ── Calendar features for future date ─────────────────────────────
            dow        = forecast_ts.dayofweek          # 0=Monday, 6=Sunday
            woy        = forecast_ts.isocalendar().week
            month      = forecast_ts.month
            year       = forecast_ts.year
            is_weekend = int(dow >= 5)
            days_to_holiday, days_after_holiday = _holiday_proximity(forecast_ts, us_holidays)

            # ── Build single-row DataFrame for model.predict() ────────────────
            feat_row = pd.DataFrame([{
                # Metadata (required by predict())
                "item_id":  item_id,
                "store_id": store_id,
                "date":     forecast_ts,
                # Raw categoricals (model._prepare_xy encodes these)
                "dept_id":       dept_id,
                "cat_id":        cat_id,
                "state_id":      state_id,
                "event_name_1":  "",   # no known future events
                "event_type_1":  "",
                "event_name_2":  "",
                "event_type_2":  "",
                # Numeric features
                "lag_1":  lag_1,  "lag_7":  lag_7,
                "lag_14": lag_14, "lag_28": lag_28,
                "rolling_7d_mean":  rolling_7d_mean,
                "rolling_28d_mean": rolling_28d_mean,
                "rolling_7d_std":   rolling_7d_std,
                "day_of_week":       dow,
                "week_of_year":      woy,
                "month":             month,
                "year":              year,
                "is_weekend":        is_weekend,
                "days_to_holiday":   days_to_holiday,
                "days_after_holiday": days_after_holiday,
                "snap_flag":         snap_flag,
                "sell_price":        sell_price,
                "price_change_pct":  0.0,
                "store_sales_7d":    store_sales_7d,
            }])

            pred = model.predict(feat_row)[0]
            forecast_val = max(0.0, float(pred["forecast"]))

            all_rows.append({
                "store_id":      store_id,
                "item_id":       item_id,
                "forecast_date": forecast_date,
                "forecast":      round(forecast_val, 4),
                "lower_80":      round(max(0.0, float(pred["lower_80"])), 4),
                "upper_80":      round(float(pred["upper_80"]), 4),
                "model_name":    pred["model_name"],
            })

            # Feed prediction back into buffer for next day's lags
            sales_buffer.append(forecast_val)
            if len(sales_buffer) > 28:
                sales_buffer.pop(0)

    logger.info(
        "Generated %d forecast rows (recursive, %d-day horizon)",
        len(all_rows), horizon,
    )
    return all_rows


# ── DB write ──────────────────────────────────────────────────────────────────

async def _write_to_db(rows: list[dict]) -> int:
    """Write forecast rows into model_forecasts using asyncpg COPY (fast bulk insert)."""
    from core.config import settings

    conn = await asyncpg.connect(
        host=settings.postgres_host,
        port=settings.postgres_port,
        database=settings.postgres_db,
        user=settings.postgres_user,
        password=settings.postgres_password,
    )

    try:
        async with conn.transaction():
            stores = list({r["store_id"] for r in rows})
            items  = list({r["item_id"]  for r in rows})
            await conn.execute(
                """
                DELETE FROM model_forecasts
                WHERE store_id = ANY($1::text[])
                  AND item_id  = ANY($2::text[])
                  AND forecast_date >= CURRENT_DATE
                """,
                stores, items,
            )

            records = [
                (
                    r["store_id"],
                    r["item_id"],
                    r["forecast_date"],
                    r["forecast"],
                    r["lower_80"],
                    r["upper_80"],
                    r["model_name"],
                )
                for r in rows
            ]
            await conn.copy_records_to_table(
                "model_forecasts",
                records=records,
                columns=["store_id", "item_id", "forecast_date",
                         "forecast", "lower_80", "upper_80", "model_name"],
            )

        logger.info("Wrote %d rows to model_forecasts", len(rows))
        return len(rows)

    finally:
        await conn.close()


# ── Entry point ───────────────────────────────────────────────────────────────

async def _run(
    stores: list[str] | None,
    items: list[str] | None,
    horizon: int,
    max_items: int = 0,
) -> None:
    model       = _load_model()
    history_df  = _load_history(stores, items, max_items, n_history=28)
    rows        = _generate_forecast_rows(model, history_df, horizon)
    written     = await _write_to_db(rows)
    logger.info("Done — %d forecast rows written to model_forecasts.", written)


def main() -> None:
    ap = argparse.ArgumentParser(description="Generate LightGBM forecasts → DB")
    ap.add_argument(
        "--stores",
        default="",
        help="Comma-separated store IDs (default: all stores in feature Parquet)",
    )
    ap.add_argument(
        "--items",
        default="",
        help="Comma-separated item IDs, e.g. FOODS_1_001,FOODS_1_002",
    )
    ap.add_argument(
        "--max-items",
        type=int,
        default=0,
        help="Cap total store-item pairs (0 = no limit). Use 50-100 for a quick demo.",
    )
    ap.add_argument(
        "--horizon",
        type=int,
        default=28,
        help="Number of future days to forecast (default: 28)",
    )
    args = ap.parse_args()

    stores = [s.strip() for s in args.stores.split(",") if s.strip()] or None
    items  = [i.strip() for i in args.items.split(",")  if i.strip()] or None

    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s  %(levelname)-8s  %(message)s",
        datefmt="%H:%M:%S",
    )
    asyncio.run(_run(stores, items, args.horizon, args.max_items))


if __name__ == "__main__":
    main()
