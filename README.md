<div align="center">

# RetailIQ
### End-to-End Retail Analytics Platform

**Raw CSV → SQL Warehouse → Cloud ML → Executive BI Dashboard**

![Python](https://img.shields.io/badge/Python-3776AB?style=flat-square&logo=python&logoColor=white)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-4169E1?style=flat-square&logo=postgresql&logoColor=white)
![Docker](https://img.shields.io/badge/Docker-2496ED?style=flat-square&logo=docker&logoColor=white)
![AWS SageMaker](https://img.shields.io/badge/AWS_SageMaker-FF9900?style=flat-square&logo=amazonaws&logoColor=white)
![scikit-learn](https://img.shields.io/badge/scikit--learn-F7931E?style=flat-square&logo=scikit-learn&logoColor=white)
![Power BI](https://img.shields.io/badge/Power_BI-F2C811?style=flat-square&logo=powerbi&logoColor=black)

</div>

Built to demonstrate the skill set a **Data Analyst / Data Scientist /
Business Analyst** would actually own end-to-end: data modeling, ETL, SQL,
Python, unsupervised learning, time-series forecasting, and
stakeholder-facing dashboards — not just a notebook with a model in it.

---

## 1. Business problem

A mid-size retailer's sales data lives in a single flat export
(order-level CSV), with no structure, no history, and no way for
stakeholders to self-serve answers. Concretely, that breaks down into
three separate business pains:

**Finance/leadership — no visibility into where money is actually made.**
Margin-eroding discounts are buried in raw transaction rows. Nobody can
answer "which regions/categories are profitable after discounting?"
without manually re-pivoting the CSV every time the question comes up.

**Marketing — no way to prioritize retention spend.**
There's no segmentation of the customer base by value or churn risk, so
retention campaigns are either blasted at everyone (wasteful) or skipped
entirely (leaky bucket).

**Planning — no forward-looking view.**
Inventory and staffing decisions are made off trailing numbers alone.
There's no forecast to plan against, so the business is reactive by
default.

Underlying all three: every new question ("how did the West region do
last quarter vs. this one?") means someone re-opening the CSV in Excel and
manually pivoting. There's no single governed source of truth, so
different people answer the same question with different numbers.

### How RetailIQ answers each pain point

| Business question | How RetailIQ answers it |
|---|---|
| Where are we making/losing money, by region and category? | Star schema in Postgres + Power BI Pages 1–2 (sales, profit margin, discount impact) |
| Which customers are valuable, and which are about to churn? | RFM segmentation (KMeans) in the SageMaker notebook → Power BI Page 3 |
| What should we expect next quarter, by region? | Prophet time-series forecast → Power BI Page 4 (forecast vs. actual) |
| Can stakeholders explore this themselves, without pinging an analyst? | A governed, modeled Power BI dashboard replaces one-off spreadsheet requests |

In short: RetailIQ turns one messy CSV into a queryable warehouse, adds
two ML-driven layers of insight (who the customers are, what's coming
next), and puts both in front of business users in a dashboard they can
explore independently — the same lifecycle a retail analytics team owns
in practice, compressed into one portfolio build.

---

## 2. System architecture

<div align="center">
<img src="assets/architecture-diagram.svg" alt="RetailIQ pipeline architecture: CSV to Postgres star schema to SageMaker to Power BI" width="100%">
</div>

**Why this shape, not something simpler:** the architecture deliberately
mirrors a real analytics-team handoff chain — ETL owns cleaning, the
warehouse owns the single source of truth, the notebook owns modeling, and
BI owns the last mile to stakeholders. Each stage writes its output back
to Postgres rather than passing data through in-memory, so any stage can
be re-run, inspected, or swapped independently (see trade-offs below).

### Tech stack

| Layer | Tool | Why this, not the obvious alternative |
|---|---|---|
| ETL | Python — pandas, SQLAlchemy | Lightweight, no orchestration overhead needed at this data volume (~10k rows) — Airflow/dbt would be over-engineering for a single nightly-scale load |
| Data warehouse | PostgreSQL (Docker) | Free, portable, and lets the project run fully locally without cloud dependency for the parts that don't need cloud |
| ML / EDA | AWS SageMaker — scikit-learn (KMeans), Prophet | Signals comfort with a managed cloud ML environment, not just local Jupyter |
| BI | Power BI Desktop | Widest enterprise adoption for the DA/BA roles this project targets over Tableau/Looker |
| Local infra | Docker Compose (Postgres + pgAdmin) | One-command reproducible environment for anyone reviewing the project |

### Project structure

```
retailiq/
├── docker-compose.yml       # Postgres + pgAdmin containers
├── .env.example              # DB credential template (copy to .env)
├── requirements.txt          # Python deps for ETL + local notebook testing
├── data/
│   ├── raw/                  # put the downloaded Kaggle CSV here
│   └── processed/            # (optional) intermediate exports
├── sql/                       # DDL — auto-runs on first Postgres container boot
│   ├── 01_dim_date.sql
│   ├── 02_dim_customer.sql
│   ├── 03_dim_product.sql
│   ├── 04_dim_region.sql
│   ├── 05_fact_sales.sql
│   └── 06_model_outputs.sql   # customer_segments, forecast_results (empty until notebook runs)
├── etl/
│   └── etl.py                 # CSV -> clean -> star schema -> Postgres
├── notebooks/
│   └── retailiq_analysis.ipynb  # EDA, RFM segmentation, forecasting — upload to SageMaker
├── powerbi/
│   └── data_model.md          # star schema diagram, connection steps, DAX measures, visual guide
└── README.md
```

---

## 3. Design decisions and trade-offs

<div align="center">
<img src="assets/star-schema.svg" alt="RetailIQ Kimball star schema: fact_sales connected to dim_customer, dim_product, dim_region, dim_date, and model output tables" width="100%">
</div>

This section exists because every non-trivial choice below has a
"why not the other thing" behind it — worth having ready for an interview
walkthrough.

**Star schema (Kimball) vs. a single denormalized table.**
Chose a proper dimensional model (`fact_sales` + `dim_customer` /
`dim_product` / `dim_region` / `dim_date`) over one flat wide table.
Trade-off: more upfront DDL and join complexity, but it's what a real BI
tool expects, keeps `fact_sales` narrow and fast to aggregate, and
demonstrates warehouse-modeling skills a flat table wouldn't.

**Surrogate keys vs. natural keys.**
Every dimension uses an integer surrogate PK (`customer_key`, etc.)
separate from the source system's business key (`customer_id`). Standard
Kimball practice — protects the schema if the source system's key format
ever changes, and keeps join performance predictable.

**Idempotent full-reload ETL vs. incremental/upsert.**
`etl.py` truncates and reloads every table on each run
(`RESTART IDENTITY CASCADE`) rather than doing incremental upserts.
Trade-off: this can't preserve historical snapshots and would not scale
to a real production pipeline with millions of rows — but at ~10k rows
with no need to track "what changed since last load," a full reload is
simpler, has zero risk of duplicate/orphaned rows, and is easier to reason
about than building CDC logic for a portfolio project. Called out
explicitly so it doesn't read as a gap in understanding.

**Two active date FKs on `fact_sales` (`order_date_key`, `ship_date_key`).**
Rather than picking one date grain and losing the other, both are kept as
separate FKs into `dim_date`, with `USERELATIONSHIP()` used in DAX to
activate whichever is needed per measure. Trade-off: adds a small amount
of DAX complexity, but avoids silently dropping the ship-date analysis
that planning actually needs.

**Model outputs written back to Postgres vs. kept in notebook memory.**
`customer_segments` and `forecast_results` are real tables, not just
notebook DataFrames. Trade-off: an extra write step in the notebook — but
it decouples BI from Python entirely, so Power BI (or any other BI tool)
can query results directly without anyone re-running the notebook, and the
segmentation/forecast becomes reusable by other consumers.

**SageMaker vs. local Jupyter for the ML stage.**
The notebook is designed to run on SageMaker, since SageMaker can't reach
a local Docker Postgres directly, the practical path is pointing it at a
temporary cloud Postgres (free-tier RDS/Supabase/Neon). Trade-off: this
adds a setup step for a portfolio reviewer vs. "just run it locally" — but
the point of using SageMaker at all is to demonstrate cloud ML-environment
fluency, not just local scripting; running it locally is left as a
documented fallback rather than the default path.

**KMeans for segmentation vs. rule-based RFM tiers or a supervised churn
model.**
Chose unsupervised KMeans over hand-coded RFM score buckets (e.g. simple
quintile scoring) because it lets natural groupings emerge from the data
rather than imposing arbitrary thresholds, and it's the more defensible
choice without labeled churn data to train a supervised model against.
Trade-off: cluster labels ("Champions", "At Risk", "Lost") need manual
interpretation after the fact, and KMeans is sensitive to feature scaling
— both worth naming as known limitations.

**Prophet for forecasting vs. ARIMA/SARIMA or a gradient-boosted model.**
Prophet was chosen for its built-in handling of seasonality/holidays with
minimal tuning, which fits a retail sales series well and keeps the
notebook focused on the analytics narrative rather than manual
stationarity testing. Trade-off: Prophet can underperform a well-tuned
SARIMA or LightGBM model on accuracy — reasonable to flag this openly if
asked, framed as a deliberate speed/interpretability choice for a
portfolio timeline rather than a ceiling on what could be built.

**Power BI vs. an open-source BI tool (Metabase/Superset).**
Power BI Desktop was chosen specifically because it's the tool most
service- and product-based DA/BA job descriptions name directly, over a
free open-source alternative that would be equally capable technically but
less directly relevant to what recruiters are screening for.

---

## 4. Dataset

**Source:** Kaggle — [Superstore Sales Dataset](https://www.kaggle.com/datasets/vivek468/superstore-dataset-final)
(also widely mirrored as "Sample - Superstore.csv," the same dataset
bundled with Tableau's sample workbooks). Free, public, ~10k rows of US
retail order data (2014–2017 in most mirrors).

> **Note:** `data/raw/Sample-Superstore.csv` in this repo is a small
> **synthetic placeholder** (500 rows) so the pipeline can be tested
> end-to-end without downloading anything first. Replace it with the real
> Kaggle file (same column layout) before running a final analysis — the
> ETL script works identically either way.

Download steps:
1. Create a free Kaggle account if needed.
2. Go to the link above → **Download**.
3. Unzip and place the CSV at `data/raw/Sample-Superstore.csv` (or pass a
   different path with `--csv` when running the ETL — see below).

---

## 5. Setup — step by step

### 5.1 Start Postgres + pgAdmin

```bash
cp .env.example .env          # then edit .env if you want custom credentials
docker compose up -d
docker compose ps             # confirm both containers show as healthy/running
```

The DDL scripts in `sql/` run automatically the first time the Postgres
container initializes its data volume, creating all 7 tables.

**Verify:**
```bash
docker exec -it retailiq_postgres psql -U retailiq_user -d retailiq -c "\dt"
```
Expect to see `dim_date`, `dim_customer`, `dim_product`, `dim_region`,
`fact_sales`, `customer_segments`, `forecast_results`.

### 5.2 Run the ETL

```bash
python3 -m venv .venv && source .venv/bin/activate   # optional but recommended
pip install -r requirements.txt

python etl/etl.py --csv data/raw/Sample-Superstore.csv
```

The script prints row counts for each table as it loads. Re-running it is
safe — it truncates and reloads everything, so surrogate keys reset
cleanly each time.

**Verify:**
```bash
docker exec -it retailiq_postgres psql -U retailiq_user -d retailiq \
  -c "SELECT COUNT(*) FROM fact_sales;"
```
Row count should match what the ETL script printed.

### 5.3 Run the SageMaker notebook

1. Open the [SageMaker console](https://console.aws.amazon.com/sagemaker/) →
   **Notebook instances → Create notebook instance** (an `ml.t3.medium` is
   plenty and free-tier eligible for light use — check current AWS
   free-tier terms).
2. Once running, click **Open Jupyter** → **Upload** →
   `notebooks/retailiq_analysis.ipynb`.
3. Since SageMaker can't reach a local Docker Postgres directly:
   - **Easiest for a portfolio demo:** point the notebook's DB cells at a
     temporary cloud Postgres (free-tier RDS or Supabase/Neon), seeded by
     pointing `etl/etl.py` at it via `.env`.
   - **Alternative:** run the notebook locally instead of on SageMaker
     (`jupyter lab notebooks/retailiq_analysis.ipynb`, same
     `requirements.txt`) — functionally identical code; note in the
     portfolio write-up that it's designed for SageMaker.
4. Update the connection cell near the top with DB host/credentials, then
   **Run All**.
5. The final section writes results into `customer_segments` and
   `forecast_results`.

**Verify:**
```bash
docker exec -it retailiq_postgres psql -U retailiq_user -d retailiq \
  -c "SELECT rfm_segment, COUNT(*) FROM customer_segments GROUP BY 1;"
```
Should show non-zero counts across a handful of segments (e.g.
"Champions", "At Risk", "Lost").

### 5.4 Connect Power BI

See **`powerbi/data_model.md`** for the full walkthrough: connection
settings, the relationship diagram, suggested DAX measures, and exactly
which visuals to build on each of the 4 dashboard pages.

Quick version:
1. Power BI Desktop → **Get Data → PostgreSQL database**.
2. Server `localhost:5432`, database from `.env`, **Import** mode.
3. Select all 7 tables → **Load**.
4. Build relationships per the table in `powerbi/data_model.md`.

---

## 6. Testing each component independently

| Component | How to test in isolation |
|---|---|
| `docker-compose.yml` | `docker compose up -d && docker compose ps` — both containers healthy |
| SQL DDL | `docker exec -it retailiq_postgres psql -U <user> -d <db> -c "\d fact_sales"` — check columns/constraints |
| `etl/etl.py` | Run against the bundled sample CSV, check printed row counts, then query Postgres directly |
| Notebook | Run cell-by-cell in Jupyter/SageMaker; each section (EDA/RFM/Forecast) prints intermediate diagnostics before writing back |
| Power BI | Load tables, check the auto-detected relationships in Model view match `powerbi/data_model.md` |