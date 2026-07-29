"""
Extract step: reads the raw Superstore-style CSV into a DataFrame.
Kept intentionally thin — in a production system this is where you'd swap
in a different source connector (S3, an API, a different file format)
without touching transform/load.
"""

import pandas as pd

RAW_PATH = "../data/raw/superstore_orders.csv"


def extract(path: str = RAW_PATH) -> pd.DataFrame:
    df = pd.read_csv(path, dtype={"postal_code": str})
    print(f"[extract] read {len(df):,} rows from {path}")
    return df


if __name__ == "__main__":
    df = extract()
    print(df.dtypes)
    print(df.head())
