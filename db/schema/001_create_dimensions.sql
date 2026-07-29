-- ============================================================
-- RetailIQ — Star Schema: Dimension Tables
-- ============================================================

DROP TABLE IF EXISTS dim_customer CASCADE;
CREATE TABLE dim_customer (
    customer_key    SERIAL PRIMARY KEY,
    customer_id     VARCHAR(20) UNIQUE NOT NULL,
    customer_name   VARCHAR(150) NOT NULL,
    segment         VARCHAR(30) NOT NULL
);

DROP TABLE IF EXISTS dim_product CASCADE;
CREATE TABLE dim_product (
    product_key     SERIAL PRIMARY KEY,
    product_id      VARCHAR(20) UNIQUE NOT NULL,
    product_name    VARCHAR(200) NOT NULL,
    category        VARCHAR(50) NOT NULL,
    sub_category    VARCHAR(50) NOT NULL
);

DROP TABLE IF EXISTS dim_region CASCADE;
CREATE TABLE dim_region (
    region_key      SERIAL PRIMARY KEY,
    region          VARCHAR(30) NOT NULL,
    state           VARCHAR(50) NOT NULL,
    city            VARCHAR(100) NOT NULL,
    postal_code     VARCHAR(20),
    UNIQUE (region, state, city, postal_code)
);

DROP TABLE IF EXISTS dim_shipmode CASCADE;
CREATE TABLE dim_shipmode (
    shipmode_key    SERIAL PRIMARY KEY,
    ship_mode       VARCHAR(30) UNIQUE NOT NULL,
    typical_days    INTEGER NOT NULL
);

DROP TABLE IF EXISTS dim_date CASCADE;
CREATE TABLE dim_date (
    date_key        INTEGER PRIMARY KEY,      -- YYYYMMDD
    full_date       DATE NOT NULL UNIQUE,
    year            INTEGER NOT NULL,
    quarter         INTEGER NOT NULL,
    month           INTEGER NOT NULL,
    month_name      VARCHAR(15) NOT NULL,
    day             INTEGER NOT NULL,
    day_of_week     INTEGER NOT NULL,
    day_name        VARCHAR(15) NOT NULL,
    is_weekend      BOOLEAN NOT NULL,
    is_holiday_season BOOLEAN NOT NULL       -- Nov/Dec flag, used in seasonality analysis
);
