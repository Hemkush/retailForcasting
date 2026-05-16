"""Seed realistic demo data — all 10 stores × 50 items.

Populates:
  daily_sales      — 90 days of historical actuals    (45,000 rows)
  model_forecasts  — 28 days of future forecasts      (14,000 rows)
  model_registry   — champion lightgbm_global entry   (1 row)
  agent_decisions  — audit trail sample               (20 rows)
  drift_alerts     — drift detection sample           (8 rows)

Usage (run from backend/):
    python seeds/demo_data.py

Safe to re-run — clears previous demo rows first.
"""

import asyncio
import json
import math
import random
import sys
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

import asyncpg
from core.config import settings

# ── Constants ──────────────────────────────────────────────────────────────────

RNG = random.Random(42)

STORES = [
    "CA_1", "CA_2", "CA_3", "CA_4",
    "TX_1", "TX_2", "TX_3",
    "WI_1", "WI_2", "WI_3",
]

# Store-level base demand multiplier — CA stores are highest-volume
STORE_MULT = {
    "CA_1": 1.20, "CA_2": 1.00, "CA_3": 0.90, "CA_4": 1.10,
    "TX_1": 1.00, "TX_2": 0.85, "TX_3": 0.95,
    "WI_1": 0.80, "WI_2": 0.75, "WI_3": 0.70,
}

# (item_id, category, base_units_per_day)
ITEMS = [
    # FOODS — high volume, 20 items
    ("FOODS_1_001", "FOODS", 12.0), ("FOODS_1_002", "FOODS",  8.5),
    ("FOODS_1_003", "FOODS", 15.0), ("FOODS_1_004", "FOODS",  6.0),
    ("FOODS_1_005", "FOODS", 10.0), ("FOODS_2_001", "FOODS",  9.0),
    ("FOODS_2_002", "FOODS", 11.5), ("FOODS_2_003", "FOODS",  7.0),
    ("FOODS_2_004", "FOODS", 13.0), ("FOODS_2_005", "FOODS",  5.5),
    ("FOODS_3_001", "FOODS", 14.0), ("FOODS_3_002", "FOODS",  8.0),
    ("FOODS_3_003", "FOODS",  9.5), ("FOODS_3_004", "FOODS",  6.5),
    ("FOODS_3_005", "FOODS", 11.0), ("FOODS_1_006", "FOODS",  7.5),
    ("FOODS_1_007", "FOODS", 10.5), ("FOODS_2_006", "FOODS", 12.5),
    ("FOODS_2_007", "FOODS",  8.0), ("FOODS_3_006", "FOODS",  9.0),
    # HOUSEHOLD — medium volume, 15 items
    ("HOUSEHOLD_1_001", "HOUSEHOLD", 4.5), ("HOUSEHOLD_1_002", "HOUSEHOLD", 3.0),
    ("HOUSEHOLD_1_003", "HOUSEHOLD", 5.5), ("HOUSEHOLD_1_004", "HOUSEHOLD", 2.5),
    ("HOUSEHOLD_1_005", "HOUSEHOLD", 6.0), ("HOUSEHOLD_2_001", "HOUSEHOLD", 3.5),
    ("HOUSEHOLD_2_002", "HOUSEHOLD", 4.0), ("HOUSEHOLD_2_003", "HOUSEHOLD", 5.0),
    ("HOUSEHOLD_2_004", "HOUSEHOLD", 2.0), ("HOUSEHOLD_2_005", "HOUSEHOLD", 3.8),
    ("HOUSEHOLD_1_006", "HOUSEHOLD", 4.2), ("HOUSEHOLD_1_007", "HOUSEHOLD", 3.2),
    ("HOUSEHOLD_2_006", "HOUSEHOLD", 5.2), ("HOUSEHOLD_2_007", "HOUSEHOLD", 2.8),
    ("HOUSEHOLD_1_008", "HOUSEHOLD", 4.8),
    # HOBBIES — low volume, weekend-heavy, 15 items
    ("HOBBIES_1_001", "HOBBIES", 2.5), ("HOBBIES_1_002", "HOBBIES", 1.5),
    ("HOBBIES_1_003", "HOBBIES", 3.0), ("HOBBIES_1_004", "HOBBIES", 1.0),
    ("HOBBIES_1_005", "HOBBIES", 2.0), ("HOBBIES_2_001", "HOBBIES", 1.8),
    ("HOBBIES_2_002", "HOBBIES", 2.2), ("HOBBIES_2_003", "HOBBIES", 1.2),
    ("HOBBIES_2_004", "HOBBIES", 2.8), ("HOBBIES_2_005", "HOBBIES", 1.6),
    ("HOBBIES_1_006", "HOBBIES", 2.4), ("HOBBIES_1_007", "HOBBIES", 1.4),
    ("HOBBIES_2_006", "HOBBIES", 2.0), ("HOBBIES_2_007", "HOBBIES", 1.0),
    ("HOBBIES_1_008", "HOBBIES", 1.8),
]

# Weekly seasonality (Mon=0 … Sun=6) by category
_DAY_MULT = {
    "FOODS":     [0.88, 0.82, 0.87, 0.93, 1.12, 1.22, 1.14],
    "HOUSEHOLD": [0.83, 0.80, 0.84, 0.88, 1.05, 1.28, 1.18],
    "HOBBIES":   [0.70, 0.68, 0.70, 0.75, 1.10, 1.45, 1.35],
}

HISTORY_DAYS  = 90
FORECAST_DAYS = 28
MODEL_NAME    = "lightgbm_global"
SEED_RUN_ID   = "seed_demo_run_001"

ITEM_IDS = [item[0] for item in ITEMS]


# ── Demand functions ───────────────────────────────────────────────────────────

def _actual_demand(base: float, store_id: str, cat: str, day: date, day_idx: int) -> float:
    """Realistic historical demand with seasonality, trend, and noise."""
    v = base * STORE_MULT[store_id]
    v *= _DAY_MULT[cat][day.weekday()]
    v *= 1 + 0.03 * day_idx / HISTORY_DAYS                      # slight trend
    month_angle = 2 * math.pi * (day.month - 1) / 12
    v *= 1 + 0.08 * math.cos(month_angle + math.pi)             # annual seasonality
    v *= RNG.gauss(1.0, 0.12)                                    # ±12% noise
    return max(0.0, round(v, 2))


def _forecast_point(
    base: float, store_id: str, cat: str, fdate: date, today: date
) -> tuple[float, float, float]:
    """Future forecast + 80% prediction interval."""
    v = base * STORE_MULT[store_id]
    v *= _DAY_MULT[cat][fdate.weekday()]
    days_ahead = (fdate - today).days
    v *= 1 + 0.03 * (1 + days_ahead / FORECAST_DAYS)            # continue trend
    month_angle = 2 * math.pi * (fdate.month - 1) / 12
    v *= 1 + 0.08 * math.cos(month_angle + math.pi)
    v = max(0.1, v)
    # Uncertainty widens with horizon (±20% at day 1, ±34% at day 28)
    sigma = 0.20 + 0.005 * days_ahead
    lower = max(0.0, round(v * (1 - sigma * 1.28), 2))
    upper = round(v * (1 + sigma * 1.28), 2)
    return round(v, 2), lower, upper


# ── DB helpers ─────────────────────────────────────────────────────────────────

async def _connect() -> asyncpg.Connection:
    return await asyncpg.connect(
        host=settings.postgres_host,
        port=settings.postgres_port,
        database=settings.postgres_db,
        user=settings.postgres_user,
        password=settings.postgres_password,
    )


async def _ensure_daily_sales(conn: asyncpg.Connection) -> None:
    await conn.execute("""
        CREATE TABLE IF NOT EXISTS daily_sales (
            id          UUID        PRIMARY KEY DEFAULT gen_random_uuid(),
            sale_date   DATE        NOT NULL,
            store_id    VARCHAR(20) NOT NULL,
            item_id     VARCHAR(50) NOT NULL,
            units_sold  FLOAT       NOT NULL,
            created_at  TIMESTAMPTZ DEFAULT NOW()
        )
    """)
    await conn.execute("""
        CREATE INDEX IF NOT EXISTS idx_daily_sales_lookup
        ON daily_sales (store_id, item_id, sale_date)
    """)


async def _clear_previous(conn: asyncpg.Connection) -> None:
    print("  Clearing previous demo rows…")
    await conn.execute("TRUNCATE daily_sales")
    await conn.execute(
        "DELETE FROM model_forecasts WHERE item_id = ANY($1::text[])", ITEM_IDS
    )
    await conn.execute(
        "DELETE FROM model_registry WHERE run_id = $1", SEED_RUN_ID
    )
    await conn.execute(
        "DELETE FROM agent_decisions WHERE run_id = $1", SEED_RUN_ID
    )
    await conn.execute(
        "DELETE FROM drift_alerts WHERE store_id = ANY($1::text[])", STORES
    )


# ── Seeding functions ──────────────────────────────────────────────────────────

async def seed_daily_sales(conn: asyncpg.Connection) -> int:
    today = date.today()
    start = today - timedelta(days=HISTORY_DAYS)
    records = []
    for store_id in STORES:
        for item_id, cat, base in ITEMS:
            for day_idx in range(HISTORY_DAYS):
                day = start + timedelta(days=day_idx)
                units = _actual_demand(base, store_id, cat, day, day_idx)
                records.append((day, store_id, item_id, units))
    await conn.copy_records_to_table(
        "daily_sales",
        records=records,
        columns=["sale_date", "store_id", "item_id", "units_sold"],
    )
    return len(records)


async def seed_model_forecasts(conn: asyncpg.Connection) -> int:
    today = date.today()
    records = []
    for store_id in STORES:
        for item_id, cat, base in ITEMS:
            for offset in range(1, FORECAST_DAYS + 1):
                fdate = today + timedelta(days=offset)
                fc, lo, hi = _forecast_point(base, store_id, cat, fdate, today)
                records.append((store_id, item_id, fdate, fc, lo, hi, MODEL_NAME))
    await conn.copy_records_to_table(
        "model_forecasts",
        records=records,
        columns=["store_id", "item_id", "forecast_date",
                 "forecast", "lower_80", "upper_80", "model_name"],
    )
    return len(records)


async def seed_model_registry(conn: asyncpg.Connection) -> None:
    # Don't overwrite a real trained champion
    real_champion = await conn.fetchval(
        "SELECT COUNT(*) FROM model_registry WHERE is_champion = true AND run_id != $1",
        SEED_RUN_ID,
    )
    if real_champion:
        print("  Skipping model_registry — real champion already exists.")
        return
    now = datetime.now(timezone.utc)
    await conn.execute(
        """
        INSERT INTO model_registry
            (model_name, version, is_champion, mape, rmse,
             interval_coverage, training_mode, promoted_at, run_id)
        VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9)
        """,
        MODEL_NAME, "v1.0.0-demo", True,
        0.1340, 2.87, 0.812,
        "full", now, SEED_RUN_ID,
    )


async def seed_agent_decisions(conn: asyncpg.Connection) -> int:
    now = datetime.now(timezone.utc)
    sample_pairs = [
        ("CA_1", "FOODS_1_001"),   ("CA_2", "FOODS_2_001"),
        ("TX_1", "HOUSEHOLD_1_001"), ("WI_1", "HOBBIES_1_001"),
        ("CA_3", "FOODS_3_001"),   ("TX_2", "FOODS_1_003"),
        ("WI_2", "HOUSEHOLD_2_001"), ("CA_4", "HOBBIES_2_001"),
        ("TX_3", "FOODS_2_002"),   ("WI_3", "FOODS_1_002"),
    ]
    root_causes = [
        "PROMOTION_EFFECT", "SEASONALITY_SHIFT", "GRADUAL_DRIFT",
        "EXTERNAL_SHOCK", "DATA_QUALITY",
    ]
    node_steps = [
        ("MonitoringNode",  "DRIFT_DETECTED"),
        ("DiagnosisNode",   "ROOT_CAUSE_IDENTIFIED"),
    ]
    rows = []
    for i, (store_id, item_id) in enumerate(sample_pairs):
        rc = root_causes[i % len(root_causes)]
        mape_before = round(RNG.uniform(0.14, 0.22), 4)
        mape_after  = round(mape_before * RNG.uniform(0.80, 0.95), 4) if RNG.random() > 0.3 else None
        for j, (node, decision) in enumerate(node_steps):
            ts = now - timedelta(hours=i * 6 + j)
            rationale = (
                f"Detected {rc} for {store_id}/{item_id}. "
                f"MAPE={mape_before:.3f}. "
                f"Recommended action: {'RETRAIN' if rc != 'DATA_QUALITY' else 'HALT_AND_ALERT'}."
            )
            outcome = "COMPLETED" if j == 0 else ("APPROVED" if RNG.random() > 0.3 else "PENDING")
            rows.append({
                "ts": ts, "node": node,
                "ctx": json.dumps({"store_id": store_id, "item_id": item_id}),
                "decision": decision, "rationale": rationale,
                "root_cause": rc, "outcome": outcome,
                "mape_before": mape_before,
                "mape_after": mape_after if j == 1 else None,
                "tokens": RNG.randint(800, 1500),
            })

    await conn.executemany(
        """
        INSERT INTO agent_decisions
            (timestamp, node, input_context, decision, rationale,
             root_cause, outcome, mape_before, mape_after,
             openai_tokens_used, run_id)
        VALUES ($1, $2, $3::jsonb, $4, $5, $6, $7, $8, $9, $10, $11)
        """,
        [
            (r["ts"], r["node"], r["ctx"], r["decision"], r["rationale"],
             r["root_cause"], r["outcome"], r["mape_before"], r["mape_after"],
             r["tokens"], SEED_RUN_ID)
            for r in rows
        ],
    )
    return len(rows)


async def seed_drift_alerts(conn: asyncpg.Connection) -> int:
    now = datetime.now(timezone.utc)
    sample = [
        ("CA_1", "FOODS_1_001",    "CONCEPT_DRIFT",    0.31, "HIGH",   False),
        ("CA_2", "FOODS_2_001",    "DATA_DRIFT",        0.24, "MEDIUM", True),
        ("TX_1", "HOUSEHOLD_1_001","SEASONALITY_DRIFT", 0.18, "LOW",    True),
        ("TX_2", "FOODS_1_003",    "CONCEPT_DRIFT",     0.28, "MEDIUM", False),
        ("WI_1", "HOBBIES_1_001",  "DATA_DRIFT",        0.22, "LOW",    True),
        ("CA_3", "FOODS_3_001",    "CONCEPT_DRIFT",     0.35, "HIGH",   False),
        ("WI_2", "HOUSEHOLD_2_001","SEASONALITY_DRIFT", 0.19, "MEDIUM", True),
        ("TX_3", "FOODS_2_002",    "DATA_DRIFT",        0.26, "MEDIUM", False),
    ]
    records = []
    for i, (store_id, item_id, drift_type, psi, severity, resolved) in enumerate(sample):
        ts = now - timedelta(hours=i * 4 + RNG.randint(0, 3))
        resolved_at = (ts + timedelta(hours=2)) if resolved else None
        records.append((ts, store_id, item_id, drift_type, psi, severity, resolved, resolved_at))

    await conn.copy_records_to_table(
        "drift_alerts",
        records=records,
        columns=["created_at", "store_id", "item_id", "drift_type",
                 "psi_score", "severity", "resolved", "resolved_at"],
    )
    return len(records)


# ── Main ───────────────────────────────────────────────────────────────────────

async def main() -> None:
    print("\nDemand-IQ demo seed -- all 10 stores x 50 items\n" + "-" * 48)

    conn = await _connect()
    try:
        await _ensure_daily_sales(conn)
        await _clear_previous(conn)

        print("  Seeding daily_sales   (90 days x 10 stores x 50 items)...")
        n = await seed_daily_sales(conn)
        print(f"    OK  {n:,} rows")

        print("  Seeding model_forecasts (28 days x 10 stores x 50 items)...")
        n = await seed_model_forecasts(conn)
        print(f"    OK  {n:,} rows")

        print("  Seeding model_registry...")
        await seed_model_registry(conn)
        print("    OK  1 champion entry (lightgbm_global v1.0.0-demo)")

        print("  Seeding agent_decisions...")
        n = await seed_agent_decisions(conn)
        print(f"    OK  {n} rows")

        print("  Seeding drift_alerts...")
        n = await seed_drift_alerts(conn)
        print(f"    OK  {n} rows")

        print("\n" + "-" * 48)
        print("Seed complete. Try these in the UI:")
        print("  Forecasts -> Store: CA_1, Item: FOODS_1_001")
        print("  Forecasts -> Store: WI_3, Item: HOBBIES_2_004")
        print("  Forecasts -> Store: TX_2, Item: HOUSEHOLD_1_003")
        print("  Agents    -> see 20 decisions across 10 store-item pairs")
        print("  Drift     -> 8 alerts (HIGH/MEDIUM/LOW mix)\n")

    finally:
        await conn.close()


if __name__ == "__main__":
    asyncio.run(main())
