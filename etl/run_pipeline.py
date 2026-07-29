"""
Orchestrates the full ETL pipeline: extract -> transform -> load.

Usage:
    python3 run_pipeline.py
"""

import time
from extract import extract
from transform import transform
from load import load


def main():
    t0 = time.time()
    print("=" * 60)
    print("RetailIQ ETL Pipeline")
    print("=" * 60)

    raw_df = extract()
    tables = transform(raw_df)
    load(tables)

    elapsed = time.time() - t0
    print("=" * 60)
    print(f"Pipeline completed in {elapsed:.2f}s")
    print("=" * 60)


if __name__ == "__main__":
    main()
