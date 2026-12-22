# Power BI Desktop Implementation Guide (Prompts P12 & P13)

Use this step-by-step guide to build your **`.pbix`** Power BI report directly on top of the cleaned CSV files generated in `data/clean/` (or directly connected to Oracle view `vw_fraud_flagged_transactions`).

---

## Part 1: Data Model & Star Schema (`P12`)

### Step 1 — Load Cleaned CSVs
1. Open **Power BI Desktop** → **Home** → **Get Data** → **Text/CSV**.
2. Load these 5 files from `c:\Users\pande\Downloads\data_analyst_project\data\clean\`:
   - `dim_date.csv`
   - `dim_customer.csv`
   - `dim_merchant.csv`
   - `dim_channel.csv`
   - `fact_transactions_scored.csv` *(includes `r1_high_amount`, `r2_velocity`, `r3_night_high_risk`, `r4_geo_cnp`, `rules_triggered`, `flagged_any`, `flagged_2plus`, `risk_band`, `mins_since_prev`)*
3. Verify data types in **Power Query Editor**:
   - `full_date`, `account_open_date` → **Date**
   - `txn_timestamp` → **Date/Time**
   - `amount`, `credit_limit`, `distance_from_home_km`, `mins_since_prev` → **Decimal Number**
   - Keys and `0/1` flags → **Whole Number**
4. Click **Close & Apply**.

### Step 2 — Build Star Schema Relationships
Open **Model View** and create 4 **One-to-Many (1:*)** relationships with **Single** cross-filter direction (from Dimension → Fact):
- `dim_date[date_key]` → `fact_transactions_scored[date_key]`
- `dim_customer[customer_key]` → `fact_transactions_scored[customer_key]`
- `dim_merchant[merchant_key]` → `fact_transactions_scored[merchant_key]`
- `dim_channel[channel_key]` → `fact_transactions_scored[channel_key]`

*(Tip: Hide the foreign key columns in the fact table from Report View so analysts use Dimension columns for slicing.)*

### Step 3 — Mark the Date Table
1. Select `dim_date` in the Fields pane.
2. Go to **Table Tools** → **Mark as date table** → choose `full_date`.
3. Sort `month_name` by `month` (**Column Tools → Sort by column → month**) so charts display Jan → Dec instead of alphabetical order.

### Step 4 — Create DAX Measures
Create a blank measure table (`_Measures`) and add these measures:

```dax
Total Transactions = COUNTROWS(fact_transactions_scored)
-- Counts total credit card transactions in the current filter context.

Total Spend = SUM(fact_transactions_scored[amount])
-- Sums the gross INR transaction value.

Labelled Fraud Txns = SUM(fact_transactions_scored[is_fraud_label])
-- Counts confirmed fraudulent transactions (ground truth label = 1).

Fraud Amount = CALCULATE(SUM(fact_transactions_scored[amount]), fact_transactions_scored[is_fraud_label] = 1)
-- Sums the monetary value lost to labelled fraud.

Fraud Rate % = DIVIDE([Labelled Fraud Txns], [Total Transactions], 0)
-- Percentage of transactions that are labelled fraud (format as 0.00%).

Flagged Txns (Any Rule) = SUM(fact_transactions_scored[flagged_any])
-- Counts transactions triggering at least 1 fraud rule (R1-R4).

True Positives (Any Rule) =
CALCULATE(
    COUNTROWS(fact_transactions_scored),
    fact_transactions_scored[flagged_any] = 1,
    fact_transactions_scored[is_fraud_label] = 1
)
-- Counts labelled fraud transactions correctly caught by at least 1 rule.

Rule Precision % = DIVIDE([True Positives (Any Rule)], [Flagged Txns (Any Rule)], 0)
-- Share of flagged alerts that are genuine fraud (format as 0.0%).

Rule Recall % = DIVIDE([True Positives (Any Rule)], [Labelled Fraud Txns], 0)
-- Share of all actual frauds caught by the rule engine (format as 0.0%).

F1 Score % = DIVIDE(2 * [Rule Precision %] * [Rule Recall %], [Rule Precision %] + [Rule Recall %], 0)
-- Harmonic mean balancing Precision and Recall (format as 0.0%).

Cross-Midnight Bursts = SUM(fact_transactions_scored[crossed_midnight_burst])
-- Counts <=10-minute velocity bursts spanning 23:5x to 00:0x midnight rollover.
```

---

## Part 2: 3-Page Report Layout (`P13`)

### Page 1: Executive Overview
- **Top KPI Row (5 Cards):** `Total Transactions`, `Total Spend`, `Fraud Rate %`, `Rule Precision %`, `Rule Recall %`
- **Visual 1 (Line & Clustered Column Chart):** Monthly `Total Transactions` (bars) vs. `Fraud Rate %` (line) by `dim_date[month_name]`
- **Visual 2 (Horizontal Bar Chart):** `Fraud Rate %` by `fact_transactions_scored[txn_region]`
- **Visual 3 (Donut / Stacked Bar):** Transaction count split by `risk_band` (`Low`, `Medium`, `High`)
- **Slicers (left sidebar or top ribbon):** `dim_date[month_name]`, `fact_transactions_scored[txn_region]`, `dim_channel[channel_name]`, `dim_customer[card_tier]`

### Page 2: Region, Merchant & Channel Risk
- **Visual 1 (Clustered Bar Chart):** `Fraud Rate %` and `Fraud Amount` by `dim_merchant[category]` (colored by `risk_level`)
- **Visual 2 (Matrix Heatmap):** Rows = `dim_merchant[category]`, Columns = `dim_channel[channel_name]`, Values = `Fraud Rate %` (conditional background color scale)
- **Visual 3 (Scatter Chart):** X = `Total Transactions`, Y = `Fraud Rate %`, Size = `Fraud Amount`, Details = `dim_merchant[merchant_name]`
- **Slicers:** `dim_merchant[risk_level]`, `fact_transactions_scored[is_international]`, `dim_customer[home_region]`

### Page 3: Fraud Rules, Velocity Alerts & Flagged Transactions
- **Visual 1 (Clustered Column Chart):** `Fraud Rate %` by `txn_hour` (00–23), highlighting `00–04` late-night window
- **Visual 2 (Table — Rule Scorecard):** Compare `R1_High_Amount`, `R2_Velocity_10min`, `R3_LateNight_HighRisk`, `R4_Geo_CNP_Anomaly`, `Any Rule`, and `2+ Rules` showing `TP`, `FP`, `FN`, `Precision %`, `Recall %` *(import `reports/sql_results/q6_rule_engine_confusion_matrix.csv` or build a disconnected summary table)*
- **Visual 3 (Flagged Transactions Detail Table):** `transaction_id`, `txn_timestamp`, `customer_id`, `category`, `txn_region`, `amount`, `mins_since_prev`, `rules_triggered`, `risk_band`, `is_fraud_label`
- **Drill-Through Page (`Customer Fraud Profile`):** Right-click any `customer_id` on Page 3 → **Drill through** → shows that customer's card tier, credit limit, transaction timeline, distance anomalies, and velocity bursts.

## Color & Formatting Tips
- **Navy Primary (`#1F4E78`):** Legitimate volume, headers, KPI titles
- **Alert Red (`#D9534F`):** Fraud metrics, `High Risk (2+ Rules)`, late-night `00–04` window
- **Amber (`#E69F00`):** `Medium Risk (1 Rule)`
- **Safe Green (`#2E8B57`):** `Low Risk` / Approved baseline
- **Neutral Slate Background (`#F8FAFC`):** Clean canvas with white rounded cards, subtle borders (`#E2E8F0`), zero clutter, consistent Segoe UI font.
