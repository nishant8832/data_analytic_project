-- =====================================================================
-- Oracle SQL Star Schema DDL (19c / 21c / XE Compatible)
-- Project #7: Credit Card Transaction and Fraud Pattern Analysis
--
-- KEY DIFFERENCES FROM SQLITE (sql/schema.sql):
--   1. INTEGER  -> NUMBER(p)        (Oracle uses typed numeric precision)
--   2. REAL     -> NUMBER(12, 2)    (fixed decimal precision for currency)
--   3. TEXT     -> VARCHAR2(n)      (bounded strings; dates use DATE/TIMESTAMP)
--   4. No PRAGMA foreign_keys = ON  (Oracle enforces FKs by default)
--   5. No DROP TABLE IF EXISTS before 23c -> use PL/SQL execute immediate block
--   6. Timestamps stored as TIMESTAMP for native interval subtraction
-- =====================================================================

-- Optional cleanup block for re-running cleanly in Oracle 19c/21c/XE:
BEGIN
    FOR t IN (
        SELECT table_name FROM user_tables
        WHERE table_name IN (
            'FACT_TRANSACTIONS', 'DIM_CHANNEL', 'DIM_MERCHANT',
            'DIM_CUSTOMER', 'DIM_DATE'
        )
    ) LOOP
        EXECUTE IMMEDIATE 'DROP TABLE ' || t.table_name || ' CASCADE CONSTRAINTS';
    END LOOP;
END;
/

CREATE TABLE dim_date (
    date_key        NUMBER(8)     PRIMARY KEY,           -- YYYYMMDD
    full_date       DATE          NOT NULL UNIQUE,
    year            NUMBER(4)     NOT NULL CHECK (year BETWEEN 2000 AND 2100),
    quarter         NUMBER(1)     NOT NULL CHECK (quarter BETWEEN 1 AND 4),
    month           NUMBER(2)     NOT NULL CHECK (month BETWEEN 1 AND 12),
    month_name      VARCHAR2(15)  NOT NULL,
    day_of_week     VARCHAR2(15)  NOT NULL,
    is_weekend      NUMBER(1)     NOT NULL CHECK (is_weekend IN (0, 1))
);

CREATE TABLE dim_customer (
    customer_key        NUMBER(10)    PRIMARY KEY,
    customer_id         VARCHAR2(20)  NOT NULL UNIQUE,
    customer_name       VARCHAR2(100) NOT NULL,
    age                 NUMBER(3)     NOT NULL CHECK (age BETWEEN 18 AND 100),
    gender              VARCHAR2(10)  NOT NULL CHECK (gender IN ('Female', 'Male', 'Other')),
    home_region         VARCHAR2(20)  NOT NULL CHECK (home_region IN ('North', 'South', 'East', 'West', 'Central')),
    home_city           VARCHAR2(60)  NOT NULL,
    card_tier           VARCHAR2(20)  NOT NULL CHECK (card_tier IN ('Classic', 'Gold', 'Platinum', 'Signature')),
    credit_limit        NUMBER(12, 2) NOT NULL CHECK (credit_limit > 0),
    account_open_date   DATE          NOT NULL
);

CREATE TABLE dim_merchant (
    merchant_key        NUMBER(10)    PRIMARY KEY,
    merchant_id         VARCHAR2(20)  NOT NULL UNIQUE,
    merchant_name       VARCHAR2(120) NOT NULL,
    category            VARCHAR2(40)  NOT NULL,
    merchant_region     VARCHAR2(20)  NOT NULL CHECK (merchant_region IN ('North', 'South', 'East', 'West', 'Central', 'International')),
    merchant_city       VARCHAR2(60)  NOT NULL,
    risk_level          VARCHAR2(10)  NOT NULL CHECK (risk_level IN ('Low', 'Medium', 'High'))
);

CREATE TABLE dim_channel (
    channel_key         NUMBER(5)     PRIMARY KEY,
    channel_name        VARCHAR2(40)  NOT NULL UNIQUE,
    is_card_present     NUMBER(1)     NOT NULL CHECK (is_card_present IN (0, 1))
);

CREATE TABLE fact_transactions (
    txn_key                 NUMBER(12)    PRIMARY KEY,
    transaction_id          VARCHAR2(20)  NOT NULL UNIQUE,
    date_key                NUMBER(8)     NOT NULL,
    customer_key            NUMBER(10)    NOT NULL,
    merchant_key            NUMBER(10)    NOT NULL,
    channel_key             NUMBER(5)     NOT NULL,
    txn_timestamp           TIMESTAMP     NOT NULL,
    txn_hour                NUMBER(2)     NOT NULL CHECK (txn_hour BETWEEN 0 AND 23),
    amount                  NUMBER(12, 2) NOT NULL CHECK (amount > 0),
    status                  VARCHAR2(15)  NOT NULL CHECK (status IN ('Approved', 'Declined')),
    txn_region              VARCHAR2(20)  NOT NULL CHECK (txn_region IN ('North', 'South', 'East', 'West', 'Central', 'International')),
    is_international        NUMBER(1)     NOT NULL CHECK (is_international IN (0, 1)),
    distance_from_home_km   NUMBER(10, 2) NOT NULL CHECK (distance_from_home_km >= 0),
    is_fraud_label          NUMBER(1)     NOT NULL CHECK (is_fraud_label IN (0, 1)),
    CONSTRAINT fk_fact_date     FOREIGN KEY (date_key)     REFERENCES dim_date(date_key),
    CONSTRAINT fk_fact_customer FOREIGN KEY (customer_key) REFERENCES dim_customer(customer_key),
    CONSTRAINT fk_fact_merchant FOREIGN KEY (merchant_key) REFERENCES dim_merchant(merchant_key),
    CONSTRAINT fk_fact_channel  FOREIGN KEY (channel_key)  REFERENCES dim_channel(channel_key)
);

CREATE INDEX idx_fact_date     ON fact_transactions(date_key);
CREATE INDEX idx_fact_customer ON fact_transactions(customer_key, txn_timestamp);
CREATE INDEX idx_fact_merchant ON fact_transactions(merchant_key);
CREATE INDEX idx_fact_channel  ON fact_transactions(channel_key);
CREATE INDEX idx_fact_fraud    ON fact_transactions(is_fraud_label);

-- Example Oracle SQL*Loader note (for loading CSVs into Oracle):
-- Run: sqlldr userid=username/password@XE control=load_fact.ctl log=load_fact.log
-- Or import cleaned CSVs via Oracle SQL Developer -> Table -> Import Data.
