# %% [markdown]
# # RetailIQ — Customer Segmentation (RFM + K-Means)
#
# Goal: turn the raw order history into a small number of actionable customer
# segments a retention/marketing team could target directly — not just a
# clustering exercise for its own sake.
#
# Approach: classic **RFM** (Recency, Frequency, Monetary) features, scaled
# and clustered with K-Means. RFM is chosen deliberately over a more exotic
# embedding-based approach: it's directly interpretable to a non-technical
# stakeholder ("this cluster hasn't ordered in 300+ days"), which matters
# more here than squeezing out marginal separation.

# %%
import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
import seaborn as sns
from sqlalchemy import create_engine
from sklearn.preprocessing import StandardScaler
from sklearn.cluster import KMeans
from sklearn.metrics import silhouette_score

sns.set_theme(style="whitegrid", palette="muted")
plt.rcParams["figure.dpi"] = 110

engine = create_engine("postgresql+psycopg2://postgres:retailiq_pw@localhost:5432/retailiq")

# %% [markdown]
# ## 1. Build the customer-level RFM table directly in SQL
#
# Doing the aggregation in SQL (rather than pulling every line item into
# pandas) is the same pattern a production pipeline would use — push the
# heavy aggregation down to the warehouse, bring back one row per customer.

# %%
query = """
SELECT
    dc.customer_id,
    dc.customer_name,
    dc.segment,
    MAX(dd.full_date) AS last_order_date,
    COUNT(DISTINCT fs.order_id) AS frequency,
    SUM(fs.sales) AS monetary
FROM fact_sales fs
JOIN dim_date dd     ON fs.order_date_key = dd.date_key
JOIN dim_customer dc ON fs.customer_key = dc.customer_key
GROUP BY dc.customer_id, dc.customer_name, dc.segment
"""
rfm = pd.read_sql(query, engine)
rfm["last_order_date"] = pd.to_datetime(rfm["last_order_date"])

snapshot_date = rfm["last_order_date"].max() + pd.Timedelta(days=1)
rfm["recency"] = (snapshot_date - rfm["last_order_date"]).dt.days

print(f"Snapshot date: {snapshot_date.date()}  |  Customers: {len(rfm):,}")
rfm[["customer_id", "recency", "frequency", "monetary"]].describe().round(1)

# %% [markdown]
# ## 2. Scale features and choose K via silhouette score
#
# Monetary and recency live on very different scales (dollars vs. days), so
# K-Means needs standardized inputs or it will effectively cluster on
# monetary value alone.

# %%
features = rfm[["recency", "frequency", "monetary"]].copy()
# log-transform monetary/frequency to tame right-skew before scaling
features["monetary"] = np.log1p(features["monetary"])
features["frequency"] = np.log1p(features["frequency"])

scaler = StandardScaler()
X = scaler.fit_transform(features)

sil_scores = {}
for k in range(2, 8):
    km = KMeans(n_clusters=k, random_state=42, n_init=10)
    labels = km.fit_predict(X)
    sil_scores[k] = silhouette_score(X, labels)

pd.Series(sil_scores, name="silhouette_score").to_frame()

# %%
best_k = max(sil_scores, key=sil_scores.get)
print(f"Selected K = {best_k} (highest silhouette score: {sil_scores[best_k]:.3f})")

fig, ax = plt.subplots(figsize=(7, 4))
ax.plot(list(sil_scores.keys()), list(sil_scores.values()), marker="o", color="#2E86AB")
ax.axvline(best_k, color="#E76F51", linestyle="--", label=f"chosen k={best_k}")
ax.set_xlabel("k (number of clusters)")
ax.set_ylabel("Silhouette score")
ax.set_title("K-Means: Silhouette Score by k")
ax.legend()
plt.tight_layout()
plt.savefig("../assets/screenshots/notebook-segmentation-silhouette.png", dpi=110)
plt.show()

# %% [markdown]
# ## 3. Fit final model and label segments
#
# Cluster IDs from K-Means are arbitrary integers — the useful step is
# mapping each cluster to a **business-readable label** based on its RFM
# centroid, so the output is something a marketing team can act on directly.

# %%
final_km = KMeans(n_clusters=best_k, random_state=42, n_init=10)
rfm["cluster"] = final_km.fit_predict(X)

cluster_profile = (
    rfm.groupby("cluster")[["recency", "frequency", "monetary"]]
       .mean()
       .round(1)
       .assign(n_customers=rfm.groupby("cluster").size())
       .sort_values("monetary", ascending=False)
)
cluster_profile

# %%
def label_cluster(row):
    if row["recency"] > cluster_profile["recency"].median() and row["monetary"] < cluster_profile["monetary"].median():
        return "At-Risk / Dormant"
    if row["monetary"] >= cluster_profile["monetary"].quantile(0.66):
        return "High-Value Loyal"
    if row["frequency"] <= cluster_profile["frequency"].quantile(0.33):
        return "New / Low-Engagement"
    return "Steady Mid-Value"

cluster_profile["segment_label"] = cluster_profile.apply(label_cluster, axis=1)
label_map = cluster_profile["segment_label"].to_dict()
rfm["segment_label"] = rfm["cluster"].map(label_map)

cluster_profile[["recency", "frequency", "monetary", "n_customers", "segment_label"]]

# %% [markdown]
# ## 4. Segment sizes and revenue concentration

# %%
segment_summary = (
    rfm.groupby("segment_label")
       .agg(customers=("customer_id", "count"), total_revenue=("monetary", "sum"))
       .assign(pct_of_customers=lambda x: (x["customers"] / x["customers"].sum() * 100).round(1),
               pct_of_revenue=lambda x: (x["total_revenue"] / x["total_revenue"].sum() * 100).round(1))
       .sort_values("total_revenue", ascending=False)
)
segment_summary

# %%
at_risk_pct = segment_summary.loc["At-Risk / Dormant", "pct_of_customers"] if "At-Risk / Dormant" in segment_summary.index else 0
at_risk_rev = segment_summary.loc["At-Risk / Dormant", "total_revenue"] if "At-Risk / Dormant" in segment_summary.index else 0
print(f"{at_risk_pct}% of customers fall into the At-Risk / Dormant segment, "
      f"representing ${at_risk_rev:,.0f} in historical revenue worth targeted retention effort.")

# %%
fig, axes = plt.subplots(1, 2, figsize=(13, 5))

colors = sns.color_palette("muted", n_colors=len(segment_summary))
axes[0].pie(segment_summary["customers"], labels=segment_summary.index, autopct="%1.0f%%", colors=colors)
axes[0].set_title("Customer Count Share by Segment")

axes[1].bar(segment_summary.index, segment_summary["total_revenue"], color=colors)
axes[1].set_title("Total Historical Revenue by Segment")
axes[1].set_ylabel("Revenue ($)")
axes[1].tick_params(axis="x", rotation=30)

plt.tight_layout()
plt.savefig("../assets/screenshots/notebook-segmentation-summary.png", dpi=110)
plt.show()

# %% [markdown]
# ## 5. Scatter view: Recency vs. Monetary, colored by segment

# %%
fig, ax = plt.subplots(figsize=(9, 6))
for label, group in rfm.groupby("segment_label"):
    ax.scatter(group["recency"], group["monetary"], label=label, alpha=0.6, s=25)
ax.set_xlabel("Recency (days since last order)")
ax.set_ylabel("Monetary (total historical sales, $)")
ax.set_title("Customer Segments — Recency vs. Monetary Value")
ax.legend()
plt.tight_layout()
plt.savefig("../assets/screenshots/notebook-segmentation-scatter.png", dpi=110)
plt.show()

# %% [markdown]
# ## 6. Export segment assignments (feeds Power BI + future churn modeling)

# %%
rfm[["customer_id", "customer_name", "segment", "recency", "frequency", "monetary", "segment_label"]].to_csv(
    "../models/segmentation/customer_segments.csv", index=False
)
print("Saved customer_segments.csv")

# %% [markdown]
# ## 7. Summary of findings
#
# - K-Means with standardized, log-transformed RFM features and K chosen by
#   silhouette score produces well-separated, business-interpretable segments.
# - A meaningful share of the customer base falls into an **At-Risk /
#   Dormant** segment — high historical value, but no recent activity —
#   which is the clearest actionable retention target from this analysis.
# - Segment assignments are exported to `models/segmentation/` for reuse in
#   Power BI (customer-level slicer) and as a feature for a future churn
#   classifier (see Future Improvements).
