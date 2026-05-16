"""CLI entry point for data ingestion.

Usage:
    python -m pipelines.ingest --dataset m5
    python -m pipelines.ingest --dataset m5 --skip-weather --skip-validation
    python -m pipelines.ingest --dataset m5 --store-departments CA_1:FOODS_1,FOODS_2,FOODS_3 TX_1:HOUSEHOLD_1,HOUSEHOLD_2
"""

import argparse
import logging
import sys
from pathlib import Path


def _build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        description="Demand-IQ data ingestion pipeline",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    p.add_argument(
        "--dataset",
        choices=["m5"],
        required=True,
        help="Dataset to ingest (only m5 supported)",
    )
    p.add_argument(
        "--raw-dir",
        default="data/raw/m5",
        help="Path to directory containing raw M5 CSV files (default: data/raw/m5)",
    )
    p.add_argument(
        "--processed-dir",
        default="data/processed",
        help="Output directory for Parquet files (default: data/processed)",
    )
    p.add_argument(
        "--store-departments",
        nargs="+",
        default=None,
        metavar="STORE:DEPT1,DEPT2",
        help=(
            "Per-store department filter. Space-separated pairs of STORE:DEPT1,DEPT2. "
            "Example: CA_1:FOODS_1,FOODS_2,FOODS_3 TX_1:HOUSEHOLD_1,HOUSEHOLD_2 "
            "Default: all stores and departments."
        ),
    )
    p.add_argument(
        "--skip-weather",
        action="store_true",
        help="Skip Open-Meteo weather fetch (useful when offline or already fetched)",
    )
    p.add_argument(
        "--skip-validation",
        action="store_true",
        help="Skip Great Expectations data quality checks",
    )
    return p


def _ingest_m5(args: argparse.Namespace) -> None:
    raw_dir = Path(args.raw_dir)
    processed_dir = Path(args.processed_dir)

    # ── Step 1: Load M5 CSVs -> Parquet ──────────────────────────────────────
    logging.info("=== Step 1/3  M5 CSV -> Parquet ===")
    from pipelines.ingest.m5_loader import load_m5_to_parquet

    store_dept_map = None
    if args.store_departments:
        store_dept_map = {}
        for pair in args.store_departments:
            if ":" not in pair:
                logging.error(
                    "Invalid --store-departments value %r — expected STORE:DEPT1,DEPT2", pair
                )
                sys.exit(1)
            store, _, dept_str = pair.partition(":")
            store_dept_map[store.strip()] = [d.strip() for d in dept_str.split(",") if d.strip()]

    out_path = load_m5_to_parquet(
        raw_dir=raw_dir,
        processed_dir=processed_dir,
        store_dept_map=store_dept_map,
    )
    logging.info("M5 Parquet written to %s", out_path)

    # ── Step 2: Fetch Open-Meteo weather ──────────────────────────────────────
    if args.skip_weather:
        logging.info("=== Step 2/3  Weather fetch SKIPPED (--skip-weather) ===")
    else:
        logging.info("=== Step 2/3  Fetching Open-Meteo weather for 10 stores ===")
        from pipelines.ingest.external_signals import fetch_and_save_weather

        weather_path = fetch_and_save_weather(processed_dir=processed_dir)
        logging.info("Weather Parquet written to %s", weather_path)

    # ── Step 3: Data quality validation ──────────────────────────────────────
    if args.skip_validation:
        logging.info("=== Step 3/3  Validation SKIPPED (--skip-validation) ===")
    else:
        logging.info("=== Step 3/3  Running data quality checks ===")
        from pipelines.features.validation import validate_m5_parquet

        ok = validate_m5_parquet(str(out_path))
        if not ok:
            logging.error("Data quality checks FAILED — inspect the output above")
            sys.exit(1)
        logging.info("All data quality checks PASSED")


def main() -> None:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s  %(levelname)-8s  %(message)s",
        datefmt="%H:%M:%S",
    )

    args = _build_parser().parse_args()

    if args.dataset == "m5":
        _ingest_m5(args)
    else:
        logging.error("Unknown dataset: %s", args.dataset)
        sys.exit(1)


if __name__ == "__main__":
    main()
