-- ============================================================
-- RetailIQ — Star Schema: Fact Table
-- Grain: one row per order line item (one product on one order)
-- ============================================================

DROP TABLE IF EXISTS fact_sales CASCADE;
CREATE TABLE fact_sales (
    sales_key           BIGSERIAL PRIMARY KEY,
    order_id            VARCHAR(20) NOT NULL,

    order_date_key      INTEGER NOT NULL REFERENCES dim_date(date_key),
    ship_date_key       INTEGER NOT NULL REFERENCES dim_date(date_key),

    customer_key        INTEGER NOT NULL REFERENCES dim_customer(customer_key),
    product_key         INTEGER NOT NULL REFERENCES dim_product(product_key),
    region_key           INTEGER NOT NULL REFERENCES dim_region(region_key),
    shipmode_key         INTEGER NOT NULL REFERENCES dim_shipmode(shipmode_key),

    quantity            INTEGER NOT NULL CHECK (quantity > 0),
    discount             NUMERIC(5,3) NOT NULL DEFAULT 0,
    sales                 NUMERIC(12,2) NOT NULL,
    profit                NUMERIC(12,2) NOT NULL,

    loaded_at             TIMESTAMP NOT NULL DEFAULT now()
);

COMMENT ON TABLE fact_sales IS
  'One row per order line item. Grain: order_id x product_id.';
