-- =====================================================================
-- SQLite Star Schema DDL
-- Project #7: Credit Card Transaction and Fraud Pattern Analysis
-- Note: For Oracle SQL equivalents, see sql/oracle_schema.sql
-- =====================================================================

PRAGMA foreign_keys = ON;

DROP TABLE IF EXISTS fact_transactions;
DROP TABLE IF EXISTS dim_channel;
DROP TABLE IF EXISTS dim_merchant;
DROP TABLE IF EXISTS dim_customer;
DROP TABLE IF EXISTS dim_date;

CREATE TABLE dim_date (
    date_key        INTEGER PRIMARY KEY,                 -- Format: YYYYMMDD
    full_date       TEXT    NOT NULL UNIQUE,             -- Format: YYYY-MM-DD
    year            INTEGER NOT NULL CHECK (year BETWEEN 2000 AND 2100),
    quarter         INTEGER NOT NULL CHECK (quarter BETWEEN 1 AND 4),
    month           INTEGER NOT NULL CHECK (month BETWEEN 1 AND 12),
    month_name      TEXT    NOT NULL,
    day_of_week     TEXT    NOT NULL,
    is_weekend      INTEGER NOT NULL CHECK (is_weekend IN (0, 1))
);

CREATE TABLE dim_customer (
    customer_key        INTEGER PRIMARY KEY,
    customer_id         TEXT    NOT NULL UNIQUE,
    customer_name       TEXT    NOT NULL,
    age                 INTEGER NOT NULL CHECK (age BETWEEN 18 AND 100),
    gender              TEXT    NOT NULL CHECK (gender IN ('Female', 'Male', 'Other')),
    home_region         TEXT    NOT NULL CHECK (home_region IN ('North', 'South', 'East', 'West', 'Central')),
    home_city           TEXT    NOT NULL,
    card_tier           TEXT    NOT NULL CHECK (card_tier IN ('Classic', 'Gold', 'Platinum', 'Signature')),
    credit_limit        REAL    NOT NULL CHECK (credit_limit > 0),
    account_open_date   TEXT    NOT NULL
);

CREATE TABLE dim_merchant (
    merchant_key        INTEGER PRIMARY KEY,
    merchant_id         TEXT    NOT NULL UNIQUE,
    merchant_name       TEXT    NOT NULL,
    category            TEXT    NOT NULL,
    merchant_region     TEXT    NOT NULL CHECK (merchant_region IN ('North', 'South', 'East', 'West', 'Central', 'International')),
    merchant_city       TEXT    NOT NULL,
    risk_level          TEXT    NOT NULL CHECK (risk_level IN ('Low', 'Medium', 'High'))
);

CREATE TABLE dim_channel (
    channel_key         INTEGER PRIMARY KEY,
    channel_name        TEXT    NOT NULL UNIQUE,
    is_card_present     INTEGER NOT NULL CHECK (is_card_present IN (0, 1))
);

CREATE TABLE fact_transactions (
    txn_key                 INTEGER PRIMARY KEY,
    transaction_id          TEXT    NOT NULL UNIQUE,
    date_key                INTEGER NOT NULL,
    customer_key            INTEGER NOT NULL,
    merchant_key            INTEGER NOT NULL,
    channel_key             INTEGER NOT NULL,
    txn_timestamp           TEXT    NOT NULL,            -- Format: YYYY-MM-DD HH:MM:SS
    txn_hour                INTEGER NOT NULL CHECK (txn_hour BETWEEN 0 AND 23),
    amount                  REAL    NOT NULL CHECK (amount > 0),
    status                  TEXT    NOT NULL CHECK (status IN ('Approved', 'Declined')),
    txn_region              TEXT    NOT NULL CHECK (txn_region IN ('North', 'South', 'East', 'West', 'Central', 'International')),
    is_international        INTEGER NOT NULL CHECK (is_international IN (0, 1)),
    distance_from_home_km   REAL    NOT NULL CHECK (distance_from_home_km >= 0),
    is_fraud_label          INTEGER NOT NULL CHECK (is_fraud_label IN (0, 1)),
    FOREIGN KEY (date_key)     REFERENCES dim_date(date_key),
    FOREIGN KEY (customer_key) REFERENCES dim_customer(customer_key),
    FOREIGN KEY (merchant_key) REFERENCES dim_merchant(merchant_key),
    FOREIGN KEY (channel_key)  REFERENCES dim_channel(channel_key)
);

-- Indexes to speed up star-schema joins and velocity window queries
CREATE INDEX idx_fact_date     ON fact_transactions(date_key);
CREATE INDEX idx_fact_customer ON fact_transactions(customer_key, txn_timestamp);
CREATE INDEX idx_fact_merchant ON fact_transactions(merchant_key);
CREATE INDEX idx_fact_channel  ON fact_transactions(channel_key);
CREATE INDEX idx_fact_fraud    ON fact_transactions(is_fraud_label);
