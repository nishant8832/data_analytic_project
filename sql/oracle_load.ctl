-- =====================================================================
-- Oracle SQL*Loader Control File: fact_transactions
-- Project #7: Credit Card Transaction and Fraud Pattern Analysis
--
-- Usage (after running sql/oracle_schema.sql):
--   sqlldr userid=username/password@XE control=sql/oracle_load.ctl ^
--          data=data/clean/fact_transactions.csv log=oracle_load.log ^
--          bad=oracle_load.bad
--
-- Load dimension tables first (dim_date, dim_customer, dim_merchant,
-- dim_channel) via SQL Developer Import Data or matching .ctl files.
-- =====================================================================

OPTIONS (SKIP=1, ERRORS=50)
LOAD DATA
INFILE '../data/clean/fact_transactions.csv'
INTO TABLE fact_transactions
APPEND
FIELDS TERMINATED BY ',' OPTIONALLY ENCLOSED BY '"'
TRAILING NULLCOLS
(
    txn_key,
    transaction_id,
    date_key,
    customer_key,
    merchant_key,
    channel_key,
    txn_timestamp           TIMESTAMP "YYYY-MM-DD HH24:MI:SS",
    txn_hour,
    amount,
    status,
    txn_region,
    is_international,
    distance_from_home_km,
    is_fraud_label
)
