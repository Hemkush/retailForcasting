"""Great Expectations data validation before every training run."""

import logging
from pathlib import Path
from typing import Tuple

import duckdb

logger = logging.getLogger(__name__)


def validate_m5_parquet(parquet_path: str) -> bool:
    """Validate m5_clean.parquet with Great Expectations + DuckDB.

    GE checks (run on a 1% sample to keep RAM bounded):
      - sales column has no nulls
      - sales >= 0 (no negative demand)
      - sell_price > 0 where present (90% threshold; new items start with nulls)
      - date and store_id have no nulls

    DuckDB check (run on full file):
      - dates in the dataset are contiguous (no calendar gaps)

    Returns True if all checks pass.
    """
    passed, details = _run_ge_checks(parquet_path)
    contiguous = _check_date_contiguity(parquet_path)

    for msg in details:
        if msg.startswith("FAIL"):
            logger.error(msg)
        else:
            logger.info(msg)

    if not contiguous:
        logger.error("Date contiguity check FAILED — gaps found in date column")
    else:
        logger.info("Date contiguity check PASSED")

    return passed and contiguous


def _run_ge_checks(parquet_path: str) -> Tuple[bool, list]:
    """Run GE expectations on a 1% random sample. Returns (success, messages)."""
    messages = []
    try:
        import pandas as pd
        import great_expectations as gx

        # Sample 1% via DuckDB — avoids loading 60 M rows into pandas
        con = duckdb.connect()
        df = con.execute(
            f"SELECT * FROM read_parquet('{parquet_path}') USING SAMPLE 1%"
        ).df()
        con.close()

        context = gx.get_context(mode="ephemeral")
        datasource = context.sources.add_pandas(name="m5_source")
        asset = datasource.add_dataframe_asset(name="m5_sample")
        batch_request = asset.build_batch_request(dataframe=df)

        suite_name = "m5_quality"
        context.add_or_update_expectation_suite(expectation_suite_name=suite_name)
        validator = context.get_validator(
            batch_request=batch_request,
            expectation_suite_name=suite_name,
        )

        validator.expect_column_values_to_not_be_null("sales")
        validator.expect_column_values_to_be_between("sales", min_value=0)
        validator.expect_column_values_to_not_be_null("date")
        validator.expect_column_values_to_not_be_null("store_id")
        validator.expect_column_values_to_not_be_null("item_id")
        # sell_price is null for items not yet on shelf; require 90% coverage
        validator.expect_column_values_to_be_between(
            "sell_price", min_value=0, mostly=0.90
        )

        result = validator.validate()
        success = result.success

        for er in result.results:
            status = "PASS" if er.success else "FAIL"
            expectation = er.expectation_config.expectation_type
            col = er.expectation_config.kwargs.get("column", "")
            messages.append(f"{status}  {expectation}({col})")

        return success, messages

    except Exception as exc:
        logger.warning("GE validation raised an exception: %s", exc)
        logger.warning("Falling back to manual DuckDB checks")
        return _manual_checks(parquet_path)


def _manual_checks(parquet_path: str) -> Tuple[bool, list]:
    """Fallback validation using plain DuckDB queries."""
    con = duckdb.connect()
    passed = True
    messages = []

    checks = [
        (
            "no null sales",
            f"SELECT COUNT(*) FROM read_parquet('{parquet_path}') WHERE sales IS NULL",
            0,
        ),
        (
            "sales >= 0",
            f"SELECT COUNT(*) FROM read_parquet('{parquet_path}') WHERE sales < 0",
            0,
        ),
        (
            "no null date",
            f"SELECT COUNT(*) FROM read_parquet('{parquet_path}') WHERE date IS NULL",
            0,
        ),
        (
            "sell_price > 0 where present",
            f"SELECT COUNT(*) FROM read_parquet('{parquet_path}') WHERE sell_price IS NOT NULL AND sell_price <= 0",
            0,
        ),
    ]

    for name, sql, expected in checks:
        count = con.execute(sql).fetchone()[0]
        ok = count == expected
        passed = passed and ok
        messages.append(f"{'PASS' if ok else 'FAIL'}  {name} (violations={count})")

    con.close()
    return passed, messages


def _check_date_contiguity(parquet_path: str) -> bool:
    """Return True if there are no calendar day gaps in the date column."""
    con = duckdb.connect()
    parquet_path = parquet_path.replace("\\", "/")
    gap_count = con.execute(f"""
        WITH dates AS (
            SELECT DISTINCT date FROM read_parquet('{parquet_path}') ORDER BY date
        ),
        gaps AS (
            SELECT date, LEAD(date) OVER (ORDER BY date) AS next_date FROM dates
        )
        SELECT COUNT(*)
        FROM gaps
        WHERE next_date IS NOT NULL
          AND (next_date::DATE - date::DATE) > 1
    """).fetchone()[0]
    con.close()
    return gap_count == 0


def validate_feature_parquet(parquet_path: str) -> bool:
    """Validate engineered feature Parquet before a training run.

    Checks: no nulls in lag columns, sales >= 0, date range contiguous.
    Returns True if all pass.
    """
    con = duckdb.connect()
    parquet_path_norm = parquet_path.replace("\\", "/")
    passed = True

    # Detect lag columns present in the file
    cols = [
        row[0]
        for row in con.execute(
            f"DESCRIBE SELECT * FROM read_parquet('{parquet_path_norm}')"
        ).fetchall()
    ]
    lag_cols = [c for c in cols if c.startswith("lag_")]

    if not lag_cols:
        logger.warning("No lag_* columns found in %s — skipping lag null check", parquet_path)
    else:
        for col in lag_cols:
            null_count = con.execute(
                f"SELECT COUNT(*) FROM read_parquet('{parquet_path_norm}') WHERE \"{col}\" IS NULL"
            ).fetchone()[0]
            if null_count > 0:
                logger.error("FAIL  null check on %s: %d nulls", col, null_count)
                passed = False
            else:
                logger.info("PASS  no nulls in %s", col)

    # sales >= 0
    neg_count = con.execute(
        f"SELECT COUNT(*) FROM read_parquet('{parquet_path_norm}') WHERE sales < 0"
    ).fetchone()[0]
    if neg_count > 0:
        logger.error("FAIL  negative sales: %d rows", neg_count)
        passed = False
    else:
        logger.info("PASS  sales >= 0")

    con.close()

    contiguous = _check_date_contiguity(parquet_path)
    if not contiguous:
        logger.error("FAIL  date contiguity")
        passed = False
    else:
        logger.info("PASS  date contiguity")

    return passed
