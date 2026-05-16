"""CLI entry point for feature engineering.

Usage:
    python -m pipelines.features
    python -m pipelines.features --clean-path data/processed/m5_clean.parquet
    python -m pipelines.features --stores CA_1 TX_1
"""

import argparse
import logging
import sys
from pathlib import Path


def _build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        description="Demand-IQ feature engineering pipeline",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    p.add_argument(
        "--clean-path",
        default="data/processed/m5_clean.parquet",
        help="Path to m5_clean.parquet (default: data/processed/m5_clean.parquet)",
    )
    p.add_argument(
        "--features-path",
        default="data/features/m5_features.parquet",
        help="Output path for feature Parquet (default: data/features/m5_features.parquet)",
    )
    p.add_argument(
        "--stores",
        nargs="+",
        default=None,
        metavar="STORE_ID",
        help="Store IDs to include (e.g. CA_1 TX_1). Default: all stores in the clean Parquet.",
    )
    return p


def main() -> None:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s  %(levelname)-8s  %(message)s",
        datefmt="%H:%M:%S",
    )

    args = _build_parser().parse_args()

    clean_path = Path(args.clean_path)
    features_path = Path(args.features_path)

    if not clean_path.exists():
        logging.error("Clean Parquet not found: %s — run ingestion first.", clean_path)
        sys.exit(1)

    logging.info("=== Feature Engineering ===")
    if args.stores:
        logging.info("Store filter: %s", ", ".join(args.stores))

    from pipelines.features.engineering import build_features

    out = build_features(
        clean_path=clean_path,
        features_path=features_path,
        stores=args.stores,
    )
    logging.info("Feature Parquet written to %s", out)


if __name__ == "__main__":
    main()
