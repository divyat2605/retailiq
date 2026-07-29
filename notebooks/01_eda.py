# %% [markdown]
# # RetailIQ — Exploratory Data Analysis
#
# This notebook profiles the RetailIQ star schema directly from PostgreSQL:
# sales/profit trends over time, category and regional performance, seasonality,
# and discount-vs-margin behavior. The goal is to surface the patterns that
# later feed the customer segmentation and forecasting notebooks, and that
# show up as KPI cards in the Power BI dashboard.

# %%
import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
import seaborn as sns
from sqlalchemy import create_engine

sns.set_theme(style="whitegrid", palette="muted")
plt.rcParams["figure.dpi"] = 110

engine = create_engine("postgresql+psycopg2://postgres:retailiq_pw@localhost:5432/retailiq")

# %% [markdown]
# ## 1. Load the fact table joined against dimensions
#
# Rather than pulling the full 6-table join for every question below, we
# build one denormalized analysis frame once — this is the same shape a BI
# tool's DirectQuery would produce under the hood.

# %%
query = """
SELECT
    fs.order_id, fs.quantity, fs.discount, fs.sales, fs.profit,
    dd.full_date AS order_date, dd.year, dd.quarter, dd.month, dd.month_name,
    dd.is_holiday_season,
    dc.segment,
    dp.category, dp.sub_category,
    dr.region, dr.state,
    dsm.ship_mode
FROM fact_sales fs
JOIN dim_date dd      ON fs.order_date_key = dd.date_key
JOIN dim_customer dc  ON fs.customer_key = dc.customer_key
JOIN dim_product dp   ON fs.product_key = dp.product_key
JOIN dim_region dr    ON fs.region_key = dr.region_key
JOIN dim_shipmode dsm ON fs.shipmode_key = dsm.shipmode_key
"""
df = pd.read_sql(query, engine)
df["order_date"] = pd.to_datetime(df["order_date"])
print(f"Loaded {len(df):,} order line items spanning "
      f"{df['order_date'].min().date()} to {df['order_date'].max().date()}")
df.head()

# %% [markdown]
# ## 2. Headline KPIs

# %%
total_sales = df["sales"].sum()
total_profit = df["profit"].sum()
total_orders = df["order_id"].nunique()
margin_pct = total_profit / total_sales * 100

print(f"Total Sales:    ${total_sales:,.0f}")
print(f"Total Profit:   ${total_profit:,.0f}")
print(f"Overall Margin: {margin_pct:.1f}%")
print(f"Distinct Orders: {total_orders:,}")
print(f"Line Items:      {len(df):,}")

# %% [markdown]
# ## 3. Monthly sales & profit trend
#
# Aggregating to month-level shows both the overall growth trend and the
# holiday-season spikes baked into the underlying data-generating process.

# %%
monthly = (
    df.set_index("order_date")
      .resample("MS")[["sales", "profit"]]
      .sum()
      .reset_index()
)

fig, ax1 = plt.subplots(figsize=(11, 4.5))
ax1.plot(monthly["order_date"], monthly["sales"], color="#2E86AB", marker="o", markersize=3, label="Sales")
ax1.set_ylabel("Sales ($)", color="#2E86AB")
ax1.tick_params(axis="y", labelcolor="#2E86AB")

ax2 = ax1.twinx()
ax2.plot(monthly["order_date"], monthly["profit"], color="#E76F51", marker="o", markersize=3, label="Profit")
ax2.set_ylabel("Profit ($)", color="#E76F51")
ax2.tick_params(axis="y", labelcolor="#E76F51")

ax1.set_title("Monthly Sales & Profit Trend")
fig.autofmt_xdate()
plt.tight_layout()
plt.savefig("../assets/screenshots/notebook-eda-monthly-trend.png", dpi=110)
plt.show()

# %% [markdown]
# ## 4. Seasonality — holiday season lift

# %%
season_summary = (
    df.groupby("is_holiday_season")["sales"]
      .agg(["sum", "mean", "count"])
      .rename(index={True: "Nov/Dec (Holiday)", False: "Rest of Year"})
)
season_summary["sum"] = season_summary["sum"].round(0)
season_summary["mean"] = season_summary["mean"].round(2)
season_summary

# %%
holiday_lift_pct = (
    (season_summary.loc["Nov/Dec (Holiday)", "mean"] / season_summary.loc["Rest of Year", "mean"]) - 1
) * 100
print(f"Average order-line sales during holiday months are "
      f"{holiday_lift_pct:.1f}% {'higher' if holiday_lift_pct > 0 else 'lower'} "
      f"than the rest of the year.")

# %% [markdown]
# ## 5. Category & sub-category profitability
#
# This is the view that later feeds the "which sub-categories are actually
# losing money" insight in the README — discount-heavy categories with thin
# base margins show up clearly as negative-profit sub-categories.

# %%
cat_summary = (
    df.groupby(["category", "sub_category"])
      .agg(sales=("sales", "sum"), profit=("profit", "sum"), orders=("order_id", "nunique"))
      .assign(margin_pct=lambda x: (x["profit"] / x["sales"] * 100).round(1))
      .sort_values("profit")
      .reset_index()
)
cat_summary

# %%
fig, ax = plt.subplots(figsize=(10, 6))
plot_df = cat_summary.sort_values("profit")
colors = ["#E76F51" if p < 0 else "#2E86AB" for p in plot_df["profit"]]
ax.barh(plot_df["sub_category"], plot_df["profit"], color=colors)
ax.axvline(0, color="black", linewidth=0.8)
ax.set_xlabel("Total Profit ($)")
ax.set_title("Profit by Sub-Category (red = net loss)")
plt.tight_layout()
plt.savefig("../assets/screenshots/notebook-eda-subcategory-profit.png", dpi=110)
plt.show()

# %% [markdown]
# ## 6. Regional performance

# %%
region_summary = (
    df.groupby("region")
      .agg(sales=("sales", "sum"), profit=("profit", "sum"))
      .assign(margin_pct=lambda x: (x["profit"] / x["sales"] * 100).round(1))
      .sort_values("sales", ascending=False)
)
region_summary

# %% [markdown]
# ## 7. Discount vs. margin relationship
#
# A core hypothesis worth checking directly: does discounting actually
# destroy margin in this data, and how sharply?

# %%
discount_bucket = pd.cut(
    df["discount"],
    bins=[-0.01, 0.0, 0.1, 0.2, 0.3, 1.0],
    labels=["0%", "1-10%", "11-20%", "21-30%", "30%+"],
)
disc_summary = (
    df.assign(discount_bucket=discount_bucket)
      .groupby("discount_bucket", observed=True)
      .apply(lambda g: (g["profit"].sum() / g["sales"].sum() * 100), include_groups=False)
      .rename("margin_pct")
      .reset_index()
)
disc_summary

# %%
fig, ax = plt.subplots(figsize=(8, 4.5))
ax.bar(disc_summary["discount_bucket"], disc_summary["margin_pct"], color="#2A9D8F")
ax.axhline(0, color="black", linewidth=0.8)
ax.set_ylabel("Margin (%)")
ax.set_xlabel("Discount Bucket")
ax.set_title("Margin Collapses as Discount Depth Increases")
plt.tight_layout()
plt.savefig("../assets/screenshots/notebook-eda-discount-margin.png", dpi=110)
plt.show()

# %% [markdown]
# ## 8. Summary of findings
#
# - Sales show a clear upward trend across the observed period, with
#   pronounced spikes in November/December consistent with holiday
#   shopping seasonality.
# - Profitability is highly uneven across sub-categories: a handful of
#   sub-categories (notably **Tables**, and heavily-discounted Office
#   Supplies lines) run at a net loss despite meaningful sales volume.
# - Deep discounting (30%+) is associated with negative or near-zero
#   margin — the relationship is close to monotonic.
#
# These findings motivate the next two notebooks: segmenting customers by
# value/recency (`02_customer_segmentation.ipynb`) and forecasting demand
# at the category/region level (`03_sales_forecasting.ipynb`).
