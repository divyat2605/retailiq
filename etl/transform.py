"""
Transform step: cleans the raw extract and reshapes it into the pieces
of the star schema (dim_customer, dim_product, dim_region, dim_shipmode,
dim_date, fact_sales) — as plain pandas DataFrames, ready for `load.py`
to write to Postgres.

Design notes:
- Data-quality checks run BEFORE modeling, so a bad row never makes it
  into a dimension table with a downstream foreign key pointing at it.
- Dimension tables are deduplicated on their natural/business key, not
  just on the full row, since the same customer/product legitimately
  appears on many orders.
- dim_date is generated to *span the full data range*, not just the
  distinct dates present, so month-over-month trend queries in Power BI
  don't silently skip empty months.
"""

from datetime import date, timedelta
import numpy as np
import pandas as pd

SHIP_MODE_DAYS = {
    "Standard Class": 5,
    "Second Class": 3,
    "First Class": 2,
    "Same Day": 0,
}

HOLIDAY_MONTHS = {11, 12}


# --------------------------------------------------------------------------
# Data quality checks
# --------------------------------------------------------------------------

def run_quality_checks(df: pd.DataFrame) -> pd.DataFrame:
    issues = {}

    # Nulls in required fields
    required_cols = [
        "order_id", "order_date", "ship_date", "customer_id", "product_id",
        "quantity", "sales",
    ]
    null_counts = df[required_cols].isnull().sum()
    issues["null_required_fields"] = int(null_counts.sum())

    # Referential sanity: ship_date should not precede order_date
    bad_dates = df["ship_date"] < df["order_date"]
    issues["ship_before_order"] = int(bad_dates.sum())

    # Outlier flags: negative sales/quantity are invalid; extreme discounts flagged
    issues["negative_sales"] = int((df["sales"] < 0).sum())
    issues["negative_quantity"] = int((df["quantity"] <= 0).sum())
    issues["discount_over_1"] = int((df["discount"] > 1).sum())

    # Duplicate line items (same order_id + product_id combo more than once
    # is legitimate in real data if it's a re-order line, so we only flag
    # *exact* full-row duplicates as true dupes)
    exact_dupes = df.duplicated(keep="first")
    issues["exact_duplicate_rows"] = int(exact_dupes.sum())

    print("[transform] data quality report:")
    for k, v in issues.items():
        print(f"    - {k}: {v}")

    # Drop rows failing hard constraints
    clean = df.copy()
    clean = clean.dropna(subset=required_cols)
    clean = clean[clean["ship_date"] >= clean["order_date"]]
    clean = clean[clean["sales"] >= 0]
    clean = clean[clean["quantity"] > 0]
    clean = clean[clean["discount"] <= 1]
    clean = clean.drop_duplicates(keep="first")

    dropped = len(df) - len(clean)
    print(f"[transform] dropped {dropped:,} rows failing quality checks "
          f"({len(clean):,} rows remain)")
    return clean


# --------------------------------------------------------------------------
# Dimension builders
# --------------------------------------------------------------------------

def build_dim_customer(df: pd.DataFrame) -> pd.DataFrame:
    dim = (
        df[["customer_id", "customer_name", "segment"]]
        .drop_duplicates(subset="customer_id")
        .reset_index(drop=True)
    )
    return dim


def build_dim_product(df: pd.DataFrame) -> pd.DataFrame:
    dim = (
        df[["product_id", "product_name", "category", "sub_category"]]
        .drop_duplicates(subset="product_id")
        .reset_index(drop=True)
    )
    return dim


def build_dim_region(df: pd.DataFrame) -> pd.DataFrame:
    dim = (
        df[["region", "state", "city", "postal_code"]]
        .drop_duplicates()
        .reset_index(drop=True)
    )
    return dim


def build_dim_shipmode(df: pd.DataFrame) -> pd.DataFrame:
    modes = df["ship_mode"].drop_duplicates().reset_index(drop=True)
    dim = pd.DataFrame({
        "ship_mode": modes,
        "typical_days": modes.map(SHIP_MODE_DAYS),
    })
    return dim


def build_dim_date(df: pd.DataFrame) -> pd.DataFrame:
    all_dates = pd.concat([
        pd.to_datetime(df["order_date"]),
        pd.to_datetime(df["ship_date"]),
    ])
    start = all_dates.min().date()
    end = all_dates.max().date()

    rows = []
    d = start
    while d <= end:
        rows.append({
            "date_key": int(d.strftime("%Y%m%d")),
            "full_date": d,
            "year": d.year,
            "quarter": (d.month - 1) // 3 + 1,
            "month": d.month,
            "month_name": d.strftime("%B"),
            "day": d.day,
            "day_of_week": d.isoweekday(),
            "day_name": d.strftime("%A"),
            "is_weekend": d.isoweekday() in (6, 7),
            "is_holiday_season": d.month in HOLIDAY_MONTHS,
        })
        d += timedelta(days=1)

    return pd.DataFrame(rows)


# --------------------------------------------------------------------------
# Fact builder
# --------------------------------------------------------------------------

def build_fact_sales(
    df: pd.DataFrame,
    dim_customer: pd.DataFrame,
    dim_product: pd.DataFrame,
    dim_region: pd.DataFrame,
    dim_shipmode: pd.DataFrame,
) -> pd.DataFrame:
    fact = df.copy()

    fact["order_date_key"] = pd.to_datetime(fact["order_date"]).dt.strftime("%Y%m%d").astype(int)
    fact["ship_date_key"] = pd.to_datetime(fact["ship_date"]).dt.strftime("%Y%m%d").astype(int)

    fact = fact.merge(
        dim_customer.reset_index().rename(columns={"index": "customer_key"})[["customer_key", "customer_id"]],
        on="customer_id", how="left",
    )
    fact = fact.merge(
        dim_product.reset_index().rename(columns={"index": "product_key"})[["product_key", "product_id"]],
        on="product_id", how="left",
    )
    fact = fact.merge(
        dim_region.reset_index().rename(columns={"index": "region_key"}),
        on=["region", "state", "city", "postal_code"], how="left",
    )
    fact = fact.merge(
        dim_shipmode.reset_index().rename(columns={"index": "shipmode_key"})[["shipmode_key", "ship_mode"]],
        on="ship_mode", how="left",
    )

    # customer_key/product_key/region_key/shipmode_key are 0-indexed from
    # reset_index(); Postgres SERIAL keys start at 1, so shift by 1 to align
    # with what load.py will actually insert.
    for key_col in ["customer_key", "product_key", "region_key", "shipmode_key"]:
        fact[key_col] = fact[key_col] + 1

    fact_cols = [
        "order_id", "order_date_key", "ship_date_key",
        "customer_key", "product_key", "region_key", "shipmode_key",
        "quantity", "discount", "sales", "profit",
    ]
    return fact[fact_cols]


def transform(raw_df: pd.DataFrame) -> dict:
    clean = run_quality_checks(raw_df)

    dim_customer = build_dim_customer(clean)
    dim_product = build_dim_product(clean)
    dim_region = build_dim_region(clean)
    dim_shipmode = build_dim_shipmode(clean)
    dim_date = build_dim_date(clean)

    fact_sales = build_fact_sales(clean, dim_customer, dim_product, dim_region, dim_shipmode)

    return {
        "dim_customer": dim_customer,
        "dim_product": dim_product,
        "dim_region": dim_region,
        "dim_shipmode": dim_shipmode,
        "dim_date": dim_date,
        "fact_sales": fact_sales,
    }


if __name__ == "__main__":
    from extract import extract
    raw = extract()
    tables = transform(raw)
    for name, tdf in tables.items():
        print(f"{name}: {tdf.shape}")
