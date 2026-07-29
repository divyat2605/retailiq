"""
Load step: writes transformed dimension + fact DataFrames to Postgres.

Idempotency note: this pipeline is designed to be re-run safely. Each run
truncates and reloads the star schema tables (via `if_exists="append"`
after the schema DDL has already run TRUNCATE/CASCADE at migration time).
For a true incremental/production pipeline you'd switch this to an
upsert-on-natural-key pattern — noted in Future Improvements.
"""

import pandas as pd
from sqlalchemy import text
from db_config import get_engine


def truncate_tables(engine):
    with engine.begin() as conn:
        conn.execute(text("""
            TRUNCATE TABLE fact_sales, dim_customer, dim_product,
                           dim_region, dim_shipmode, dim_date
            RESTART IDENTITY CASCADE;
        """))
    print("[load] truncated existing star schema tables")


def load(tables: dict):
    engine = get_engine()
    truncate_tables(engine)

    # Dimensions first (fact table has FK constraints against them)
    load_order = ["dim_customer", "dim_product", "dim_region", "dim_shipmode", "dim_date", "fact_sales"]

    for name in load_order:
        df = tables[name]
        df.to_sql(name, engine, if_exists="append", index=False, method="multi", chunksize=1000)
        print(f"[load] loaded {len(df):,} rows into {name}")

    print("[load] done.")


if __name__ == "__main__":
    from extract import extract
    from transform import transform

    raw = extract()
    tables = transform(raw)
    load(tables)
