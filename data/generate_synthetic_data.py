"""
Generates a synthetic, Superstore-shaped retail transactions dataset.

This mimics the structure and statistical texture of the classic Kaggle
"Superstore" dataset (order/customer/product/region/ship fields) but with
fully synthetic values, so the pipeline can be developed and demoed without
redistributing the original licensed dataset.

Run:
    python3 generate_synthetic_data.py
Output:
    ../data/raw/superstore_orders.csv
"""

import random
from datetime import timedelta, date
import numpy as np
import pandas as pd
from faker import Faker

fake = Faker()
Faker.seed(42)
random.seed(42)
np.random.seed(42)

N_CUSTOMERS = 800
N_PRODUCTS = 300
N_ORDERS = 9800  # order line items (rows), Superstore-scale

REGIONS = {
    "West": ["California", "Washington", "Oregon", "Nevada", "Arizona"],
    "East": ["New York", "Pennsylvania", "New Jersey", "Massachusetts", "Virginia"],
    "Central": ["Texas", "Illinois", "Ohio", "Michigan", "Wisconsin"],
    "South": ["Florida", "Georgia", "North Carolina", "Tennessee", "Alabama"],
}

SEGMENTS = ["Consumer", "Corporate", "Home Office"]

CATEGORIES = {
    "Furniture": ["Bookcases", "Chairs", "Tables", "Furnishings"],
    "Office Supplies": ["Binders", "Paper", "Storage", "Art", "Labels", "Envelopes", "Fasteners", "Supplies"],
    "Technology": ["Phones", "Machines", "Accessories", "Copiers"],
}

SHIP_MODES = ["Standard Class", "Second Class", "First Class", "Same Day"]
SHIP_MODE_WEIGHTS = [0.60, 0.20, 0.15, 0.05]
SHIP_MODE_DAYS = {"Standard Class": 5, "Second Class": 3, "First Class": 2, "Same Day": 0}

# Fixed pool of (region, state, city, postal_code) "store locations" so that
# dim_region behaves like a real dimension (a few hundred distinct locations
# reused across thousands of orders) instead of a fresh fake city per row.
LOCATION_POOL = []
for region, states in REGIONS.items():
    for state in states:
        for _ in range(4):
            LOCATION_POOL.append({
                "region": region,
                "state": state,
                "city": fake.city(),
                "postal_code": fake.postcode(),
            })

# --- Build dimension pools -------------------------------------------------

customers = []
for i in range(N_CUSTOMERS):
    customers.append({
        "customer_id": f"CU-{10000+i}",
        "customer_name": fake.name(),
        "segment": np.random.choice(SEGMENTS, p=[0.55, 0.30, 0.15]),
    })
customers_df = pd.DataFrame(customers)

products = []
# base cost/price curves differ meaningfully by category to create realistic
# margin spread (some sub-categories are structurally low/negative margin,
# which is what the "Results / Insights" section later reports on)
category_price_range = {
    "Furniture": (60, 1200),
    "Office Supplies": (2, 150),
    "Technology": (30, 2500),
}
for i in range(N_PRODUCTS):
    category = np.random.choice(list(CATEGORIES.keys()), p=[0.20, 0.55, 0.25])
    sub_category = random.choice(CATEGORIES[category])
    lo, hi = category_price_range[category]
    base_price = round(np.random.uniform(lo, hi), 2)
    products.append({
        "product_id": f"PR-{20000+i}",
        "product_name": f"{sub_category} Item {i}",
        "category": category,
        "sub_category": sub_category,
        "base_price": base_price,
    })
products_df = pd.DataFrame(products)

# --- Simulate order line items ---------------------------------------------

YEARS = [2022, 2023, 2024, 2025]
# gentle, controlled YoY growth in order volume (business is growing modestly)
YEAR_WEIGHTS = np.array([1.0, 1.15, 1.30, 1.45])
YEAR_WEIGHTS = YEAR_WEIGHTS / YEAR_WEIGHTS.sum()

# smooth monthly seasonality curve: a real holiday bump in Nov/Dec, a small
# back-to-school bump in Sep, and a slight summer dip -- but nothing so
# extreme it swamps the trend at quarterly granularity
MONTH_WEIGHTS = np.array([0.85, 0.80, 0.90, 0.95, 0.95, 0.90,
                           0.85, 0.90, 1.05, 1.00, 1.35, 1.55])
MONTH_WEIGHTS = MONTH_WEIGHTS / MONTH_WEIGHTS.sum()

rows = []
order_counter = 1

for i in range(N_ORDERS):
    cust = customers_df.sample(1, random_state=None).iloc[0]
    prod = products_df.sample(1, random_state=None).iloc[0]
    loc = random.choice(LOCATION_POOL)
    region, state = loc["region"], loc["state"]
    ship_mode = np.random.choice(SHIP_MODES, p=SHIP_MODE_WEIGHTS)

    year = int(np.random.choice(YEARS, p=YEAR_WEIGHTS))
    month = int(np.random.choice(range(1, 13), p=MONTH_WEIGHTS))
    # pick a valid day for that year/month (handles Feb length, 30 vs 31 days)
    if month == 12:
        next_month_first = date(year + 1, 1, 1)
    else:
        next_month_first = date(year, month + 1, 1)
    days_in_month = (next_month_first - date(year, month, 1)).days
    day = random.randint(1, days_in_month)
    order_date = date(year, month, day)

    ship_date = order_date + timedelta(days=SHIP_MODE_DAYS[ship_mode] + random.randint(0, 2))

    quantity = np.random.choice([1, 2, 3, 4, 5, 6], p=[0.35, 0.25, 0.15, 0.12, 0.08, 0.05])
    discount = np.random.choice([0.0, 0.1, 0.15, 0.2, 0.3, 0.5], p=[0.45, 0.20, 0.15, 0.10, 0.07, 0.03])

    unit_price = prod["base_price"]
    sales = round(unit_price * quantity * (1 - discount), 2)

    # margin structurally varies by category, with Furniture "Tables" and
    # deep-discounted Office Supplies items running thin/negative margin --
    # deliberately, to give the profitability analysis something real to find
    base_margin = {"Furniture": 0.12, "Office Supplies": 0.28, "Technology": 0.20}[prod["category"]]
    if prod["sub_category"] == "Tables":
        base_margin -= 0.18
    if discount >= 0.3:
        base_margin -= 0.25
    noise = np.random.normal(0, 0.05)
    margin_rate = base_margin + noise
    profit = round(sales * margin_rate, 2)

    rows.append({
        "order_id": f"ORD-{order_counter:06d}",
        "order_date": order_date.isoformat(),
        "ship_date": ship_date.isoformat(),
        "ship_mode": ship_mode,
        "customer_id": cust["customer_id"],
        "customer_name": cust["customer_name"],
        "segment": cust["segment"],
        "region": region,
        "state": state,
        "city": loc["city"],
        "postal_code": loc["postal_code"],
        "product_id": prod["product_id"],
        "product_name": prod["product_name"],
        "category": prod["category"],
        "sub_category": prod["sub_category"],
        "quantity": int(quantity),
        "discount": float(discount),
        "sales": float(sales),
        "profit": float(profit),
    })
    order_counter += 1

df = pd.DataFrame(rows)
df = df.sort_values("order_date").reset_index(drop=True)

out_path = "raw/superstore_orders.csv"
df.to_csv(out_path, index=False)
print(f"Wrote {len(df)} rows to {out_path}")
print(df.head())
print("\nDate range:", df["order_date"].min(), "to", df["order_date"].max())
print("\nCategory mix:\n", df["category"].value_counts())
