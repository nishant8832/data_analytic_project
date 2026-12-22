# Viva Preparation & Code Walkthrough Guide (Prompt P18)

## Simple 30-Second Elevator Pitch
> "My project analyzes **12,000+ credit card transactions** using a **star schema** in Python, SQLite, and Oracle SQL. First, I cleaned raw data issues—duplicates, missing values, mixed date formats, and negative amounts—and logged every fix in a data-quality audit CSV. Then I implemented **4 transparent fraud rules**, including a **SQL `LAG()` window-function velocity check** that even catches rapid back-to-back charges crossing midnight (`23:57 → 00:02`). Finally, I evaluated flagged alerts against labelled fraud using **precision and recall**, reconciled Python totals with SQL totals via 10 automated tests, and presented insights in both a **Streamlit app** and a **Power BI layout**."

---

## 10 Likely Viva Questions & Strong Answers

### Q1. Why did you choose a **star schema** instead of one big flat table?
A star schema separates measurable events (`fact_transactions`) from descriptive attributes (`dim_date`, `dim_customer`, `dim_merchant`, `dim_channel`). This eliminates redundant text storage, improves join performance, prevents update anomalies, and works natively with Power BI relationships and Oracle SQL indexes.

### Q2. Why did you inject errors into a synthetic dataset instead of using only a clean CSV?
Real-world banking data is messy. By injecting exact duplicates, missing values, invalid negative/sentinel amounts, inconsistent casing, mixed timestamp formats, and midnight boundary bursts with a fixed seed (`42`), I demonstrated reproducible, auditable cleaning in `reports/data_quality_log.csv` without silently dropping rows.

### Q3. How does your **SQL velocity check** work, and why is `LAG()` better than self-joining?
`LAG(txn_timestamp) OVER (PARTITION BY customer_key ORDER BY txn_timestamp, transaction_id)` fetches the previous transaction timestamp for the **same cardholder** in a single ordered pass. It is cleaner, faster, and scales much better than an $O(n^2)$ self-join.

### Q4. How did you handle the **midnight time edge case**?
If you partition velocity checks by calendar date (`date_key`), a pair at `23:58:00` and `00:02:00` looks like the first transaction of a new day and gets missed! Instead, I partitioned only by `customer_key` and subtracted full timestamps:
- In **SQLite:** `(julianday(txn_timestamp) - julianday(prev_timestamp)) * 1440`
- In **Oracle SQL:** `(CAST(txn_timestamp AS DATE) - CAST(prev_timestamp AS DATE)) * 1440`

### Q5. Why is **accuracy** a bad metric for credit card fraud?
Because fraud is **severely imbalanced (~3%)**. A dumb model that predicts "Not Fraud" for every single transaction would score **97% accuracy** while catching **0% of actual fraud**. That is why we report **Precision**, **Recall**, and **F1 Score**.

### Q6. Explain the trade-off between **Precision** and **Recall** in your project.
- **Any Rule (`1+ Rules`):** High **Recall** (catches most fraud), lower **Precision** (more false alarms that may annoy genuine customers).
- **Strict (`2+ Rules`):** Higher **Precision** (fewer false positives — safe to auto-block or require hard OTP), slightly lower **Recall**.
In real banking, teams combine both into tiered actions (auto-block high risk, step-up alert medium risk).

### Q7. What are the main differences between your **SQLite** and **Oracle SQL** scripts?
1. Data types: `INTEGER` → `NUMBER(p)`, `REAL` → `NUMBER(12,2)`, `TEXT` → `VARCHAR2(n)`, timestamp text → `TIMESTAMP`.
2. Date difference: `julianday()` subtraction → `CAST(ts AS DATE)` subtraction `* 1440`.
3. Date truncation: `substr(ts,1,10)` → `TRUNC(ts)`.
4. Row limiting: `LIMIT n` → `FETCH FIRST n ROWS ONLY`.
5. Drop-if-exists: SQLite supports `DROP TABLE IF EXISTS`; Oracle 19c/21c uses a PL/SQL `EXECUTE IMMEDIATE` block.

### Q8. How did you verify that your pipeline has no bugs or silent losses?
I wrote `tests/test_pipeline.py` with **10 automated PASS/FAIL tests**: no duplicate PKs, no nulls in required columns, valid value ranges, 0 orphan FKs, Python sum == SQL sum (`diff < 0.01`), Python rule confusion matrix == SQL confusion matrix, realistic class imbalance, midnight burst detection, acceptance criteria check, and data-quality log check.

### Q9. What caused your **false negatives** (missed fraud) and **false positives**?
- **False Negatives:** Subtle low-amount test frauds (~₹250–₹2,800) placed in daytime domestic low/medium-risk merchants — fixed thresholds intentionally don't catch those without causing massive false alarms.
- **False Positives:** Genuine high-ticket purchases (e.g., electronics/jewelry), genuine international travel, and planted legitimate cross-midnight pairs.

### Q10. What would you improve in Version 2?
Train a supervised ML model (Logistic Regression / Random Forest / XGBoost with class weights or SMOTE) using the 4 rule features plus behavioral customer baselines (e.g., deviation from a cardholder's personal 30-day average spend), and connect Power BI directly to the Oracle view `vw_fraud_flagged_transactions`.
