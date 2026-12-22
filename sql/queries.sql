-- =====================================================================
-- SQLite Analytical Queries (7 Named Queries)
-- Project #7: Credit Card Transaction and Fraud Pattern Analysis
-- Parsed by src/03_load_sql.py using "-- QUERY: <name>" markers.
-- Oracle SQL equivalents (with syntax differences marked) are in
-- sql/oracle_queries.sql.
-- =====================================================================

-- QUERY: q1_overall_summary
-- Business Question: What is the overall transaction volume, value, and fraud rate?
SELECT
    COUNT(*)                                                                  AS total_transactions,
    ROUND(SUM(amount), 2)                                                     AS total_amount,
    ROUND(AVG(amount), 2)                                                     AS avg_amount,
    SUM(is_fraud_label)                                                       AS labelled_fraud_count,
    ROUND(100.0 * SUM(is_fraud_label) / COUNT(*), 2)                          AS fraud_rate_pct,
    ROUND(SUM(CASE WHEN is_fraud_label = 1 THEN amount ELSE 0 END), 2)        AS fraud_amount,
    ROUND(100.0 * SUM(CASE WHEN is_fraud_label = 1 THEN amount ELSE 0 END)
          / SUM(amount), 2)                                                   AS fraud_value_share_pct
FROM fact_transactions;

-- QUERY: q2_monthly_fraud_trend
-- Business Question 1: How do transaction volume and fraud rate change month by month?
-- Oracle difference: No change needed for standard JOIN/GROUP BY/SUM/CASE.
SELECT
    d.year,
    d.month,
    d.month_name,
    COUNT(*)                                                                  AS txn_count,
    ROUND(SUM(f.amount), 2)                                                   AS total_amount,
    SUM(f.is_fraud_label)                                                     AS fraud_count,
    ROUND(100.0 * SUM(f.is_fraud_label) / COUNT(*), 2)                        AS fraud_rate_pct,
    ROUND(SUM(CASE WHEN f.is_fraud_label = 1 THEN f.amount ELSE 0 END), 2)    AS fraud_amount
FROM fact_transactions f
JOIN dim_date d ON f.date_key = d.date_key
GROUP BY d.year, d.month, d.month_name
ORDER BY d.year, d.month;

-- QUERY: q3_region_fraud_breakdown
-- Business Question 2: Which transaction regions carry the highest fraud rate and value loss?
SELECT
    f.txn_region,
    COUNT(*)                                                                  AS txn_count,
    ROUND(SUM(f.amount), 2)                                                   AS total_amount,
    SUM(f.is_fraud_label)                                                     AS fraud_count,
    ROUND(100.0 * SUM(f.is_fraud_label) / COUNT(*), 2)                        AS fraud_rate_pct,
    ROUND(SUM(CASE WHEN f.is_fraud_label = 1 THEN f.amount ELSE 0 END), 2)    AS fraud_amount,
    ROUND(AVG(CASE WHEN f.is_fraud_label = 1 THEN f.amount END), 2)           AS avg_fraud_ticket
FROM fact_transactions f
GROUP BY f.txn_region
ORDER BY fraud_rate_pct DESC, fraud_amount DESC;

-- QUERY: q4_category_and_channel_risk
-- Business Question 3: Which merchant categories and channels are most exposed to fraud?
SELECT
    m.category,
    m.risk_level,
    COUNT(*)                                                                  AS txn_count,
    SUM(f.is_fraud_label)                                                     AS fraud_count,
    ROUND(100.0 * SUM(f.is_fraud_label) / COUNT(*), 2)                        AS fraud_rate_pct,
    ROUND(SUM(CASE WHEN f.is_fraud_label = 1 THEN f.amount ELSE 0 END), 2)    AS fraud_amount,
    ROUND(AVG(f.amount), 2)                                                   AS avg_txn_amount
FROM fact_transactions f
JOIN dim_merchant m ON f.merchant_key = m.merchant_key
GROUP BY m.category, m.risk_level
ORDER BY fraud_rate_pct DESC, fraud_amount DESC;

-- QUERY: q5_velocity_window_lag
-- Business Question 4: Which transactions are rapid-velocity bursts (<= 10 min since previous txn),
-- including cross-midnight pairs (e.g., 23:57 -> 00:02)?
-- Oracle difference: Replace (julianday(a) - julianday(b)) * 1440 with
--   (CAST(txn_timestamp AS DATE) - CAST(prev_timestamp AS DATE)) * 1440
WITH ordered_txns AS (
    SELECT
        f.transaction_id,
        c.customer_id,
        f.txn_timestamp,
        f.amount,
        f.is_fraud_label,
        LAG(f.txn_timestamp) OVER (
            PARTITION BY f.customer_key
            ORDER BY f.txn_timestamp, f.transaction_id
        ) AS prev_timestamp
    FROM fact_transactions f
    JOIN dim_customer c ON f.customer_key = c.customer_key
),
gaps AS (
    SELECT
        transaction_id,
        customer_id,
        prev_timestamp,
        txn_timestamp,
        ROUND((julianday(txn_timestamp) - julianday(prev_timestamp)) * 1440.0, 2) AS mins_since_prev,
        amount,
        is_fraud_label
    FROM ordered_txns
    WHERE prev_timestamp IS NOT NULL
)
SELECT
    transaction_id,
    customer_id,
    prev_timestamp,
    txn_timestamp,
    mins_since_prev,
    amount,
    is_fraud_label,
    CASE WHEN substr(prev_timestamp, 1, 10) != substr(txn_timestamp, 1, 10)
         THEN 1 ELSE 0 END AS crossed_midnight
FROM gaps
WHERE mins_since_prev <= 10.0
ORDER BY mins_since_prev ASC, amount DESC;

-- QUERY: q6_rule_engine_confusion_matrix
-- Business Question 5: How accurately do our 4 rule-based fraud flags detect labelled fraud?
-- (Evaluates Precision, Recall, and F1 per rule and combined.)
-- Oracle difference: Replace julianday diff with DATE subtraction * 1440.
WITH base AS (
    SELECT
        f.txn_key,
        f.transaction_id,
        f.customer_key,
        f.txn_timestamp,
        f.txn_hour,
        f.amount,
        f.is_international,
        f.distance_from_home_km,
        f.is_fraud_label,
        c.credit_limit,
        m.risk_level,
        ch.is_card_present,
        LAG(f.txn_timestamp) OVER (
            PARTITION BY f.customer_key
            ORDER BY f.txn_timestamp, f.transaction_id
        ) AS prev_timestamp
    FROM fact_transactions f
    JOIN dim_customer c  ON f.customer_key = c.customer_key
    JOIN dim_merchant m  ON f.merchant_key = m.merchant_key
    JOIN dim_channel  ch ON f.channel_key  = ch.channel_key
),
rules AS (
    SELECT
        txn_key,
        is_fraud_label,
        CASE WHEN amount >= 20000 OR amount >= 0.50 * credit_limit THEN 1 ELSE 0 END AS r1_high_amount,
        CASE WHEN prev_timestamp IS NOT NULL
                  AND (julianday(txn_timestamp) - julianday(prev_timestamp)) * 1440.0 <= 10.0
             THEN 1 ELSE 0 END AS r2_velocity,
        CASE WHEN txn_hour BETWEEN 0 AND 4
                  AND (risk_level = 'High' OR is_international = 1)
                  AND amount >= 5000
             THEN 1 ELSE 0 END AS r3_night_high_risk,
        CASE WHEN distance_from_home_km >= 800
                  AND is_card_present = 0
                  AND amount >= 8000
             THEN 1 ELSE 0 END AS r4_geo_cnp
    FROM base
),
scored AS (
    SELECT
        is_fraud_label,
        r1_high_amount,
        r2_velocity,
        r3_night_high_risk,
        r4_geo_cnp,
        (r1_high_amount + r2_velocity + r3_night_high_risk + r4_geo_cnp) AS rules_triggered,
        CASE WHEN (r1_high_amount + r2_velocity + r3_night_high_risk + r4_geo_cnp) >= 1
             THEN 1 ELSE 0 END AS flagged_any,
        CASE WHEN (r1_high_amount + r2_velocity + r3_night_high_risk + r4_geo_cnp) >= 2
             THEN 1 ELSE 0 END AS flagged_2plus
    FROM rules
)
SELECT
    'R1_High_Amount' AS rule_name,
    SUM(CASE WHEN r1_high_amount = 1 AND is_fraud_label = 1 THEN 1 ELSE 0 END) AS tp,
    SUM(CASE WHEN r1_high_amount = 1 AND is_fraud_label = 0 THEN 1 ELSE 0 END) AS fp,
    SUM(CASE WHEN r1_high_amount = 0 AND is_fraud_label = 1 THEN 1 ELSE 0 END) AS fn,
    SUM(CASE WHEN r1_high_amount = 0 AND is_fraud_label = 0 THEN 1 ELSE 0 END) AS tn
FROM scored
UNION ALL
SELECT
    'R2_Velocity_10min',
    SUM(CASE WHEN r2_velocity = 1 AND is_fraud_label = 1 THEN 1 ELSE 0 END),
    SUM(CASE WHEN r2_velocity = 1 AND is_fraud_label = 0 THEN 1 ELSE 0 END),
    SUM(CASE WHEN r2_velocity = 0 AND is_fraud_label = 1 THEN 1 ELSE 0 END),
    SUM(CASE WHEN r2_velocity = 0 AND is_fraud_label = 0 THEN 1 ELSE 0 END)
FROM scored
UNION ALL
SELECT
    'R3_LateNight_HighRisk',
    SUM(CASE WHEN r3_night_high_risk = 1 AND is_fraud_label = 1 THEN 1 ELSE 0 END),
    SUM(CASE WHEN r3_night_high_risk = 1 AND is_fraud_label = 0 THEN 1 ELSE 0 END),
    SUM(CASE WHEN r3_night_high_risk = 0 AND is_fraud_label = 1 THEN 1 ELSE 0 END),
    SUM(CASE WHEN r3_night_high_risk = 0 AND is_fraud_label = 0 THEN 1 ELSE 0 END)
FROM scored
UNION ALL
SELECT
    'R4_Geo_CNP_Anomaly',
    SUM(CASE WHEN r4_geo_cnp = 1 AND is_fraud_label = 1 THEN 1 ELSE 0 END),
    SUM(CASE WHEN r4_geo_cnp = 1 AND is_fraud_label = 0 THEN 1 ELSE 0 END),
    SUM(CASE WHEN r4_geo_cnp = 0 AND is_fraud_label = 1 THEN 1 ELSE 0 END),
    SUM(CASE WHEN r4_geo_cnp = 0 AND is_fraud_label = 0 THEN 1 ELSE 0 END)
FROM scored
UNION ALL
SELECT
    'Combined_Any_Rule',
    SUM(CASE WHEN flagged_any = 1 AND is_fraud_label = 1 THEN 1 ELSE 0 END),
    SUM(CASE WHEN flagged_any = 1 AND is_fraud_label = 0 THEN 1 ELSE 0 END),
    SUM(CASE WHEN flagged_any = 0 AND is_fraud_label = 1 THEN 1 ELSE 0 END),
    SUM(CASE WHEN flagged_any = 0 AND is_fraud_label = 0 THEN 1 ELSE 0 END)
FROM scored
UNION ALL
SELECT
    'Combined_2Plus_Rules',
    SUM(CASE WHEN flagged_2plus = 1 AND is_fraud_label = 1 THEN 1 ELSE 0 END),
    SUM(CASE WHEN flagged_2plus = 1 AND is_fraud_label = 0 THEN 1 ELSE 0 END),
    SUM(CASE WHEN flagged_2plus = 0 AND is_fraud_label = 1 THEN 1 ELSE 0 END),
    SUM(CASE WHEN flagged_2plus = 0 AND is_fraud_label = 0 THEN 1 ELSE 0 END)
FROM scored;

-- QUERY: q7_hourly_and_tier_risk
-- Business Question: What times of day (0-23) show peak fraud concentration?
SELECT
    f.txn_hour,
    CASE
        WHEN f.txn_hour BETWEEN 0 AND 4  THEN 'Late Night (00-04)'
        WHEN f.txn_hour BETWEEN 5 AND 11 THEN 'Morning (05-11)'
        WHEN f.txn_hour BETWEEN 12 AND 17 THEN 'Afternoon (12-17)'
        ELSE 'Evening (18-23)'
    END AS time_band,
    COUNT(*)                                                                  AS txn_count,
    SUM(f.is_fraud_label)                                                     AS fraud_count,
    ROUND(100.0 * SUM(f.is_fraud_label) / COUNT(*), 2)                        AS fraud_rate_pct,
    ROUND(AVG(f.amount), 2)                                                   AS avg_amount
FROM fact_transactions f
GROUP BY f.txn_hour
ORDER BY f.txn_hour;
