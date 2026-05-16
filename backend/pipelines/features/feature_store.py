"""Feature store: online serving via Redis cache backed by Parquet.

Public API
----------
get_features(item_id, store_id, feature_date)
    → dict of feature values for a single item-store-date.
    Checks Redis first; falls back to Parquet lookup on cache miss.

materialize_to_redis(features_path, days_back)
    → Loads the most recent N days from the feature Parquet into Redis
    so that subsequent get_features() calls are served entirely from cache.
"""

import json
import logging
import os
from datetime import date, timedelta
from pathlib import Path
from typing import Dict, List, Optional

import duckdb
import redis as redis_lib

logger = logging.getLogger(__name__)

FEATURES_PATH = Path("data/features/m5_features.parquet")
CACHE_TTL_SECONDS = 86_400   # 24 hours
_BATCH_SIZE = 5_000

_redis_client: Optional[redis_lib.Redis] = None


# ── Redis connection ─────────────────────────────────────────────────────────

def _get_redis() -> redis_lib.Redis:
    """Return a singleton Redis client, initialised lazily."""
    global _redis_client
    if _redis_client is None:
        url = _get_redis_url()
        _redis_client = redis_lib.Redis.from_url(url, decode_responses=True)
        logger.debug("Redis connected: %s", url)
    return _redis_client


def _get_redis_url() -> str:
    """Resolve Redis URL from pydantic settings or env fallback."""
    try:
        from core.config import settings
        return settings.redis_url
    except Exception:
        return os.getenv("REDIS_URL", "redis://localhost:6379")


def _cache_key(item_id: str, store_id: str, feature_date: date) -> str:
    return f"features:{item_id}:{store_id}:{feature_date.isoformat()}"


# ── Serialisation helpers ────────────────────────────────────────────────────

def _to_python(value):
    """Convert numpy / pandas scalar types to plain Python for JSON."""
    try:
        import numpy as np
        if isinstance(value, np.integer):
            return int(value)
        if isinstance(value, np.floating):
            return None if np.isnan(value) else float(value)
        if isinstance(value, float) and (value != value):  # NaN check without numpy
            return None
    except ImportError:
        pass
    if hasattr(value, "isoformat"):
        return value.isoformat()
    return value


def _serialize_row(row: dict) -> dict:
    return {k: _to_python(v) for k, v in row.items()}


# ── Online serving ────────────────────────────────────────────────────────────

def get_features(
    item_id: str,
    store_id: str,
    feature_date: date,
    features_path: Path = FEATURES_PATH,
) -> Optional[Dict]:
    """Return pre-computed features for a single item-store-date.

    Lookup order:
      1. Redis cache  (O(1), ~1 ms)
      2. Parquet file (DuckDB predicate pushdown, ~50-200 ms)

    Returns None when no features exist for the requested combination
    (e.g. item not yet introduced at that date).
    """
    r = _get_redis()
    key = _cache_key(item_id, store_id, feature_date)

    cached = r.get(key)
    if cached is not None:
        return json.loads(cached)

    # ── Cache miss: query Parquet ──────────────────────────────────────────
    path_s = str(features_path).replace("\\", "/")
    con = duckdb.connect()
    df = con.execute(
        f"""
        SELECT * FROM read_parquet('{path_s}')
        WHERE item_id  = ?
          AND store_id = ?
          AND date     = ?
        LIMIT 1
        """,
        [item_id, store_id, feature_date],
    ).fetchdf()
    con.close()

    if df.empty:
        return None

    record = _serialize_row(df.iloc[0].to_dict())
    r.setex(key, CACHE_TTL_SECONDS, json.dumps(record))
    return record


def get_features_batch(
    entity_rows: List[Dict],
    features_path: Path = FEATURES_PATH,
) -> List[Optional[Dict]]:
    """Fetch features for a list of {item_id, store_id, feature_date} dicts.

    Uses Redis pipeline for cache hits and a single DuckDB query for misses.
    Returns results in the same order as entity_rows.
    """
    r = _get_redis()

    # ── 1. Check Redis for all keys ────────────────────────────────────────
    keys = [
        _cache_key(row["item_id"], row["store_id"], row["feature_date"])
        for row in entity_rows
    ]
    cached_values = r.mget(keys)

    results: List[Optional[Dict]] = [None] * len(entity_rows)
    miss_indices: List[int] = []

    for i, raw in enumerate(cached_values):
        if raw is not None:
            results[i] = json.loads(raw)
        else:
            miss_indices.append(i)

    if not miss_indices:
        return results

    # ── 2. Batch Parquet lookup for misses ─────────────────────────────────
    miss_rows = [entity_rows[i] for i in miss_indices]
    path_s = str(features_path).replace("\\", "/")
    con = duckdb.connect()

    import pandas as pd
    query_df = pd.DataFrame([
        {
            "item_id": row["item_id"],
            "store_id": row["store_id"],
            "date": row["feature_date"],
        }
        for row in miss_rows
    ])
    con.register("_query_df", query_df)

    df = con.execute(f"""
        SELECT f.*
        FROM read_parquet('{path_s}') f
        INNER JOIN _query_df q
               ON  f.item_id  = q.item_id
              AND  f.store_id = q.store_id
              AND  f.date     = q.date
    """).fetchdf()
    con.close()

    # Index result rows by (item_id, store_id, date)
    lookup = {
        (row["item_id"], row["store_id"], str(row["date"])): row
        for row in (df.to_dict("records") if not df.empty else [])
    }

    pipe = r.pipeline(transaction=False)
    for idx, miss_row in zip(miss_indices, miss_rows):
        fd = miss_row["feature_date"]
        record = lookup.get((miss_row["item_id"], miss_row["store_id"], fd.isoformat()))
        if record is not None:
            record = _serialize_row(record)
            pipe.setex(keys[idx], CACHE_TTL_SECONDS, json.dumps(record))
            results[idx] = record
    pipe.execute()

    return results


# ── Batch materialisation ─────────────────────────────────────────────────────

def materialize_to_redis(
    features_path: Path = FEATURES_PATH,
    days_back: int = 28,
) -> int:
    """Load the most recent days_back days of features into Redis.

    Uses the max date present in the Parquet file as the reference point,
    so it works correctly for both historical (M5) and live data.

    Returns the number of records written to Redis.
    """
    path_s = str(features_path).replace("\\", "/")
    con = duckdb.connect()

    max_date_row = con.execute(
        f"SELECT MAX(date) FROM read_parquet('{path_s}')"
    ).fetchone()
    if not max_date_row or max_date_row[0] is None:
        logger.warning("Feature Parquet is empty — nothing to materialise")
        con.close()
        return 0

    max_date = max_date_row[0]
    cutoff = max_date - timedelta(days=days_back)
    logger.info(
        "Materialising features from %s → %s (days_back=%d)…",
        cutoff, max_date, days_back,
    )

    df = con.execute(f"""
        SELECT * FROM read_parquet('{path_s}')
        WHERE date >= '{cutoff}'
    """).fetchdf()
    con.close()

    if df.empty:
        logger.warning("No rows in date range — nothing to materialise")
        return 0

    r = _get_redis()
    records = df.to_dict("records")
    count = 0

    for batch_start in range(0, len(records), _BATCH_SIZE):
        pipe = r.pipeline(transaction=False)
        batch = records[batch_start: batch_start + _BATCH_SIZE]
        for raw_row in batch:
            record = _serialize_row(raw_row)
            fd = record.get("date") or ""
            key = f"features:{record['item_id']}:{record['store_id']}:{fd}"
            pipe.setex(key, CACHE_TTL_SECONDS, json.dumps(record))
        pipe.execute()
        count += len(batch)
        logger.info("  … %d / %d rows written", count, len(records))

    logger.info("Materialisation complete: %d records → Redis", count)
    return count
