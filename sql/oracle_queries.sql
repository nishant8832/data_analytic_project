-- =====================================================================
-- Oracle SQL Views & Analytical Queries (19c / 21c / XE Compatible)
-- Project #7: Credit Card Transaction and Fraud Pattern Analysis
--
-- Syntax differences vs SQLite marked inline with "-- [ORACLE DIFF]".
-- =====================================================================

-- Reusable analytical view for Power BI DirectQuery / Import
CREATE OR REPLACE VIEW vw_fraud_flagged_transactions AS
WITH ordered_txns AS (
    SELECT
        f.txn_key,
        f.transaction_id,
        f.date_key,
        f.customer_key,
        c.customer_id,
        c.card_tier,
        c.home_region,
        c.credit_limit,
        f.merchant_key,
        m.merchant_name,
        m.category,
        m.risk_level,
        f.channel_key,
        ch.channel_name,
        ch.is_card_present,
        f.txn_timestamp,
        f.txn_hour,
        f.amount,
        f.status,
        f.txn_region,
        f.is_international,
        f.distance_from_home_km,
        f.is_fraud_label,
        LAG(f.txn_timestamp) OVER (
            PARTITION BY f.customer_key
            ORDER BY f.txn_timestamp, f.transaction_id
        ) AS prev_timestamp
    FROM fact_transactions f
    JOIN dim_customer c  ON f.customer_key = c.customer_key
    JOIN dim_merchant m  ON f.merchant_key = m.merchant_key
    JOIN dim_channel  ch ON f.channel_key  = ch.channel_key
),
with_gaps AS (
    SELECT
        t.*,
        -- [ORACLE DIFF] Use DATE subtraction * 1440 instead of SQLite julianday()
        CASE
            WHEN t.prev_timestamp IS NOT NULL
            THEN ROUND((CAST(t.txn_timestamp AS DATE) - CAST(t.prev_timestamp AS DATE)) * 1440, 2)
            ELSE NULL
        END AS mins_since_prev
    FROM ordered_txns t
)
SELECT
    w.*,
    CASE WHEN w.amount >= 20000 OR w.amount >= 0.50 * w.credit_limit THEN 1 ELSE 0 END AS r1_high_amount,
    CASE WHEN w.mins_since_prev IS NOT NULL AND w.mins_since_prev <= 10 THEN 1 ELSE 0 END AS r2_velocity,
    CASE WHEN w.txn_hour BETWEEN 0 AND 4
              AND (w.risk_level = 'High' OR w.is_international = 1)
              AND w.amount >= 5000
         THEN 1 ELSE 0 END AS r3_night_high_risk,
    CASE WHEN w.distance_from_home_km >= 800
              AND w.is_card_present = 0
              AND w.amount >= 8000
         THEN 1 ELSE 0 END AS r4_geo_cnp
FROM with_gaps w;

-- View 2: Summary metrics per rule for dashboard monitoring
CREATE OR REPLACE VIEW vw_fraud_rule_metrics AS
WITH scored AS (
    SELECT
        is_fraud_label,
        r1_high_amount,
        r2_velocity,
        r3_night_high_risk,
        r4_geo_cnp,
        CASE WHEN (r1_high_amount + r2_velocity + r3_night_high_risk + r4_geo_cnp) >= 1
             THEN 1 ELSE 0 END AS flagged_any
    FROM vw_fraud_flagged_transactions
)
SELECT
    'Combined_Any_Rule' AS rule_name,
    SUM(CASE WHEN flagged_any = 1 AND is_fraud_label = 1 THEN 1 ELSE 0 END) AS tp,
    SUM(CASE WHEN flagged_any = 1 AND is_fraud_label = 0 THEN 1 ELSE 0 END) AS fp,
    SUM(CASE WHEN flagged_any = 0 AND is_fraud_label = 1 THEN 1 ELSE 0 END) AS fn,
    ROUND(
        100.0 * SUM(CASE WHEN flagged_any = 1 AND is_fraud_label = 1 THEN 1 ELSE 0 END)
        / NULLIF(SUM(flagged_any), 0), 2
    ) AS precision_pct,
    ROUND(
        100.0 * SUM(CASE WHEN flagged_any = 1 AND is_fraud_label = 1 THEN 1 ELSE 0 END)
        / NULLIF(SUM(is_fraud_label), 0), 2
    ) AS recall_pct
FROM scored;

-- Query 1: Monthly fraud trend
SELECT
    d.year,
    d.month,
    d.month_name,
    COUNT(*)                                                                  AS txn_count,
    ROUND(SUM(f.amount), 2)                                                   AS total_amount,
    SUM(f.is_fraud_label)                                                     AS fraud_count,
    ROUND(100.0 * SUM(f.is_fraud_label) / COUNT(*), 2)                        AS fraud_rate_pct
FROM fact_transactions f
JOIN dim_date d ON f.date_key = d.date_key
GROUP BY d.year, d.month, d.month_name
ORDER BY d.year, d.month;

-- Query 2: Velocity alerts including midnight crossings
-- [ORACLE DIFF] TRUNC(timestamp) compares calendar dates instead of substr(ts,1,10)
SELECT
    transaction_id,
    customer_id,
    prev_timestamp,
    txn_timestamp,
    mins_since_prev,
    amount,
    is_fraud_label,
    CASE WHEN TRUNC(prev_timestamp) != TRUNC(txn_timestamp) THEN 1 ELSE 0 END AS crossed_midnight
FROM vw_fraud_flagged_transactions
WHERE r2_velocity = 1
ORDER BY mins_since_prev ASC, amount DESC;
-- [ORACLE DIFF] Use FETCH FIRST 50 ROWS ONLY instead of LIMIT 50.
