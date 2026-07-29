# Building `RetailIQ.pbix`

A `.pbix` file can only be authored in Power BI Desktop (Windows), so it isn't generated as part of this
repo's automated pipeline — but every table it needs is already sitting in Postgres, ready to connect to.
This is a build guide, not a placeholder disclaimer: follow it and you'll have the real dashboard in
under an hour.

## 1. Connect

```
Power BI Desktop → Get Data → PostgreSQL database
Server:   localhost   Port: 5432   Database: retailiq
Mode:     DirectQuery
```

Load: `fact_sales`, `dim_customer`, `dim_product`, `dim_region`, `dim_shipmode`, `dim_date`.
Power BI will auto-detect the FK relationships from the schema; verify them in Model view.

For the segmentation and forecast pages, also load the two exported CSVs as flat tables:
- `models/segmentation/customer_segments.csv`
- `models/forecasting/quarterly_forecast.csv`

## 2. Suggested pages

**Page 1 — Executive Overview**
KPI cards: Total Sales, Total Profit, Margin %, Order Count (all computed with the DAX measures below).
A line/bar combo of monthly Sales vs. Profit, and a card row for MoM/QoQ change.

**Page 2 — Regional & Category Performance**
Matrix: Region × Category, values = Sales, Profit, Margin %. Drill-through into sub-category and
into `fact_sales` order-level detail. This is where the Tables-sub-category loss shows up.

**Page 3 — Customer Segments**
Bar chart of segment_label vs. revenue, table of segment_label vs. customer count, scatter of
recency vs. monetary colored by segment_label (join `customer_segments.csv` to `dim_customer` on
`customer_id`).

**Page 4 — Forecast**
Line chart per category: actual quarterly sales (from `fact_sales`) vs. `yhat` from
`quarterly_forecast.csv`, with `yhat_lower`/`yhat_upper` as a shaded confidence band.

## 3. Core DAX measures

```DAX
Total Sales = SUM(fact_sales[sales])
Total Profit = SUM(fact_sales[profit])
Margin % = DIVIDE([Total Profit], [Total Sales])
Order Count = DISTINCTCOUNT(fact_sales[order_id])

Sales YoY % =
VAR PriorYear = CALCULATE([Total Sales], SAMEPERIODLASTYEAR(dim_date[full_date]))
RETURN DIVIDE([Total Sales] - PriorYear, PriorYear)
```

## 4. Once built

Save as `dashboards/RetailIQ.pbix` in this folder, export a few page screenshots to
`assets/screenshots/`, and swap them into the README's Screenshots section in place of the
placeholder image tags.
