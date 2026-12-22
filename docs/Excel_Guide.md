# Excel Power Query & Pivot Table Route (Prompt P14)

Use this guide if your faculty asks for an **Excel workbook route** alongside (or instead of) Power BI / Streamlit. It uses the exact raw and cleaned CSVs from this repository and provides reconciliation formulas matching our verified Python and SQL totals.

---

## Part 1: Clean Raw Data in Excel Power Query
1. Open a blank Excel workbook → save as `reports/Credit_Card_Fraud_Excel_Dashboard.xlsx`.
2. Go to **Data** → **Get Data** → **From File** → **From Text/CSV** → select **`data/raw/transactions_raw.csv`** → click **Transform Data**.
3. Apply these Power Query cleaning steps in order (matches `src/02_clean_data.py`):
   - **Remove Duplicates:** Select `transaction_id` column → **Home** → **Remove Rows** → **Remove Duplicates** *(removes **120** duplicate rows)*.
   - **Fix Mixed Timestamps:** Right-click `txn_timestamp` → **Change Type** → **Using Locale…** → Data Type: **Date/Time**, Locale: **English (India)** or parse ISO/DMY/YMD variants using **Add Column → Custom Column** → handle error rows cleanly. *(If Power Query flags mixed US/IN locales, use `DateTime.FromText` with explicit fallback.)*
   - **Remove Invalid Amounts:** Filter `amount` → **Number Filters** → **Greater Than `0`** AND **Less Than `1000000`** *(removes 18 negative, 10 zero, and 6 sentinel rows)*.
   - **Fix Text Casing & Spaces:** Select `status` and `txn_region` → **Transform** → **Format** → **Trim**, then **Capitalize Each Word**.
   - **Replace Nulls:**
     - `status`: **Replace Values** → `null` → `Approved` *(25 rows)*.
     - `distance_from_home_km`: replace negative values (`<0`) with `null`, then fill domestic nulls with domestic median and international nulls with international median *(10 negative + 53 null rows)*.
     - `txn_region`: merge with `merchants_raw.csv` on `merchant_key` and coalesce missing `txn_region` with `merchant_region` *(44 rows)*.
   - **Add Hour Column:** Select parsed `txn_timestamp` → **Add Column** → **Time** → **Hour** (`txn_hour`).
4. Repeat **Trim / Capitalize Each Word / Remove Duplicates** for `customers_raw.csv` (8 duplicate `customer_id`, 11 invalid/null ages → median `46`, 5 null genders → `Other`) and `merchants_raw.csv` (4 null cities → `Unknown`).
5. Click **Close & Load To…** → **Only Create Connection** + check **Add this data to the Data Model** (for multi-table Pivot Tables).

*(Fast shortcut for presentations: load the already-cleaned **`data/clean/fact_transactions_scored.csv`** directly — it already includes `r1_high_amount`, `r2_velocity`, `r3_night_high_risk`, `r4_geo_cnp`, `flagged_any`, `flagged_2plus`, and `risk_band`!)*

---

## Part 2: Build 5 Pivot Tables (Answering All 5 Business Questions)
Create one sheet named `Pivot_Analysis` and insert Pivot Tables from `fact_transactions_scored`:

1. **Q1 — Monthly Fraud Trend:** Rows = `month_name` (sorted Jan–Dec by `month`), Values = Count of `transaction_id`, Sum of `is_fraud_label`, Sum of `amount`, Calculated Field `Fraud Rate % = is_fraud_label / transaction_id`.
2. **Q2 — Fraud by Transaction Region:** Rows = `txn_region`, Values = Count of `transaction_id`, Sum of `is_fraud_label`, Calculated Field `Fraud Rate %`, Sum of `amount` (filter `is_fraud_label = 1` or add `Fraud Amount` helper column `=IF(is_fraud_label=1, amount, 0)`).
3. **Q3 — Fraud by Merchant Category & Risk Level:** Rows = `risk_level`, `category`; Values = Count of `transaction_id`, Sum of `is_fraud_label`, `Fraud Rate %`, `Fraud Amount`.
4. **Q4 — Hourly Pattern & Late-Night Risk:** Rows = `txn_hour` (0–23), Values = Count of `transaction_id`, Sum of `is_fraud_label`, `Fraud Rate %`. Highlight hours `0–4`.
5. **Q5 — Rule Engine Comparison:** Create a small summary table using `COUNTIFS` (formulas below) comparing `R1–R4`, `flagged_any`, and `flagged_2plus` against `is_fraud_label`.

---

## Part 3: Dashboard Sheet with Slicers
Create a sheet named `Dashboard`:
- **4 KPI Cards** (linked via `=` to cells above Pivot Tables):
  - Total Transactions (`11,996`)
  - Total Value (`₹57,605,805.22`)
  - Fraud Rate (`2.98%` / `358` txns)
  - Fraud Value Share (`34.22%` / `₹19,714,282.80`)
- **3 Pivot Charts:**
  1. Combo Chart — Monthly Transactions (Clustered Column) + Fraud Rate % (Line on secondary axis)
  2. Horizontal Bar Chart — Fraud Rate % by Transaction Region
  3. Horizontal Bar Chart — Fraud Rate % by Merchant Category
- **Slicers** (**PivotChart Analyze → Insert Slicer**): `txn_region`, `category`, `channel_name`, `month_name`.
  - Right-click each Slicer → **Report Connections** → check **all Pivot Tables** so every chart updates together!

---

## Part 4: Cross-Check Formulas (Verify Against Python & SQL!)
Put these formulas on a `Checks` sheet (assuming `fact_transactions_scored` is loaded on a sheet named `Scored` with columns `I=amount`, `N=is_fraud_label`, `AE=flagged_any`, `AF=flagged_2plus` — adjust column letters to match your sheet header row!):

```excel
Total Transactions:   =COUNTA(Scored!B2:B11997)
Total Amount (INR):   =SUM(Scored!I2:I11997)
Labelled Fraud Count: =SUM(Scored!N2:N11997)
Fraud Rate %:         =SUM(Scored!N2:N11997)/COUNTA(Scored!B2:B11997)
Fraud Amount (INR):   =SUMIFS(Scored!I2:I11997, Scored!N2:N11997, 1)

True Positives (Any): =COUNTIFS(Scored!AE2:AE11997, 1, Scored!N2:N11997, 1)
False Positives(Any): =COUNTIFS(Scored!AE2:AE11997, 1, Scored!N2:N11997, 0)
False Negatives(Any): =COUNTIFS(Scored!AE2:AE11997, 0, Scored!N2:N11997, 1)
Precision % (Any):    =TP_Cell/(TP_Cell+FP_Cell)
Recall % (Any):       =TP_Cell/(TP_Cell+FN_Cell)
```

**Expected Reconciliation Targets:**
- Total Transactions = **`11,996`**
- Total Amount = **`57,605,805.22`**
- Labelled Fraud = **`358`** (**`2.98%`**)
- Fraud Amount = **`19,714,282.80`** (**`34.22%`**)
- `Combined_Any_Rule`: TP = **`319`**, FP = **`279`**, FN = **`39`**, Precision = **`53.34%`**, Recall = **`89.11%`**
- `Combined_2Plus_Rules`: TP = **`267`**, FP = **`13`**, FN = **`91`**, Precision = **`95.36%`**, Recall = **`74.58%`**
