-- ============================================================
-- RetailIQ — Indexes
-- Star-schema fact tables are join-heavy on dimension keys and
-- frequently filtered/grouped on date, region, and category.
-- These indexes target exactly those access patterns.
-- ============================================================

CREATE INDEX idx_fact_sales_order_date ON fact_sales (order_date_key);
CREATE INDEX idx_fact_sales_customer   ON fact_sales (customer_key);
CREATE INDEX idx_fact_sales_product    ON fact_sales (product_key);
CREATE INDEX idx_fact_sales_region     ON fact_sales (region_key);
CREATE INDEX idx_fact_sales_shipmode   ON fact_sales (shipmode_key);
CREATE INDEX idx_fact_sales_order_id   ON fact_sales (order_id);

CREATE INDEX idx_dim_product_category ON dim_product (category, sub_category);
CREATE INDEX idx_dim_region_lookup    ON dim_region (region, state);
CREATE INDEX idx_dim_date_year_month  ON dim_date (year, month);
