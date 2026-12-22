# Credit Card Transaction and Fraud Pattern Analysis

**Project No.:** 7 | **Domain:** Banking and Finance | **Stack:** Python, SQLite / Oracle SQL, Power BI, Streamlit

## Problem Statement
Credit card fraud represents only a small fraction of total card volume, yet high-ticket, late-night, cross-border, and rapid-velocity bursts cause outsized financial loss. This project builds a reproducible, end-to-end analytics pipeline that cleans noisy transaction data with an auditable quality log, loads a 5-table star schema, detects suspicious transactions using **4 transparent fraud rules** (including a **SQL `LAG()` velocity check** handling midnight rollovers), evaluates accuracy via **precision and recall**, and delivers both an interactive **Streamlit dashboard** and a **Power BI Desktop guide**.

## Key Verified Results
| Metric | Value |
|---|---|
| Cleaned Transactions | **11,996** (`dim_date`: 365, `dim_customer`: 400, `dim_merchant`: 80, `dim_channel`: 6) |
| Total Transaction Value | **₹57,605,805.22** (exact Python–SQL diff: `0.0000`) |
| Labelled Fraud Count / Rate | **358** (**2.98%**) |
| Labelled Fraud Value / Share | **₹19,714,282.80** (**34.22%** of total value!) |
| Average Ticket (Overall vs. Fraud) | **₹4,802.08** vs. **₹55,067.83** |
| Late-Night Fraud Share (`00:00–04:59`) | **56.70%** of all labelled fraud |
| Highest-Risk Region | **International** (**15.65%** fraud rate, 85 fraud txns) |
| Highest-Risk Category | **Electronics** (**6.79%** fraud rate, 92 fraud txns; Jewelry close behind at **6.77%**) |
| Cross-Midnight Velocity Bursts (`≤10 min`) | **21** detected (**9** true fraud), exact SQL–Python match |
| Combined Rule Engine (`Any Rule: 1+`) | Precision **53.34%** · Recall **89.11%** · F1 **66.73%** (TP=319, FP=279, FN=39) |
| Combined Rule Engine (`Strict: 2+ Rules`) | Precision **95.36%** · Recall **74.58%** · F1 **83.70%** (TP=267, FP=13, FN=91) |
| Data-Quality Audit Log | **20 rules logged**, **689 total rows affected** |
| Automated Pipeline Tests | **10 / 10 PASSED** (`reports/test_results.csv`) |

## Folder Structure
```text
data_analyst_project/
├── app/
│   └── streamlit_app.py              # Interactive Streamlit dashboard (P11)
├── data/
│   ├── raw/                          # Raw CSVs with injected quality issues (P4)
│   ├── clean/                        # Cleaned star-schema + scored CSVs (P6)
│   └── fraud_analytics.db            # Built SQLite database (P8)
├── docs/
│   ├── 01_Synopsis.md                # One-page synopsis, objectives & 6-week plan (P2)
│   ├── 02_SRS.md                     # Functional & non-functional SRS (P3)
│   ├── 03_Report.md                  # Final project report in Markdown (P17)
│   ├── 03_Report.html                # Print-ready HTML report (Ctrl+P -> PDF)
│   ├── Data_Dictionary.xlsx          # Formatted Excel data dictionary & rules (P5)
│   ├── ER_Diagram.md                 # Star-schema diagram & draw.io guide (P7)
│   ├── ER_Diagram.png                # Rendered high-res star-schema ER diagram
│   ├── Excel_Guide.md                # Excel Power Query & Pivot Table guide (P14)
│   ├── GitHub_Steps.md               # Step-by-step GitHub & Streamlit deploy guide
│   ├── PowerBI_Guide.md              # Power BI star schema, DAX & 3-page layout (P12-P13)
│   └── Viva_Prep.md                  # 30-sec pitch & 10 viva Q&As (P18)
├── notebooks/
│   └── Analysis.ipynb                # Step-by-step Jupyter notebook (P10)
├── reports/
│   ├── charts/                       # 4 publication-ready PNG charts (P9)
│   ├── sql_results/                  # CSV outputs of all 7 SQL queries (P8)
│   ├── data_quality_log.csv          # Complete cleaning audit log (P6)
│   ├── kpis.json                     # Machine-readable verified KPIs (P9)
│   └── test_results.csv              # 10 PASS/FAIL test outputs (P15)
├── sql/
│   ├── schema.sql                    # SQLite star-schema DDL
│   ├── queries.sql                   # 7 analytical SQLite queries incl. LAG()
│   ├── oracle_schema.sql             # Oracle 19c/21c/XE DDL & migration notes
│   ├── oracle_load.ctl               # Oracle SQL*Loader control file for fact CSV
│   └── oracle_queries.sql            # Oracle views & queries with diff markers
├── src/
│   ├── 01_generate_data.py           # Fixed-seed (42) raw data generator
│   ├── 02_clean_data.py              # Auditable pandas cleaning script
│   ├── 03_load_sql.py                # SQLite loader + query runner
│   ├── 04_analysis_charts.py         # Fraud rules, KPIs & 4 PNG charts
│   ├── 05_build_data_dictionary.py   # Excel data dictionary generator
│   ├── 06_build_notebook.py          # Jupyter notebook builder
│   ├── 07_build_er_diagram.py        # High-res ER diagram PNG generator
│   └── 08_build_report_html.py       # Print-ready HTML/PDF report builder
├── tests/
│   └── test_pipeline.py              # 10 automated PASS/FAIL checks (P15)
├── requirements.txt
├── index.html                        # Standalone project dashboard portal
├── styles.css                        # External stylesheet for index.html
└── README.md
```

## How to Run in 5 Steps
1. **Install dependencies:** `pip install -r requirements.txt`
2. **Generate raw data & clean it:** `python src/01_generate_data.py && python src/02_clean_data.py`
3. **Load SQLite star schema & run 7 SQL queries:** `python src/03_load_sql.py`
4. **Compute KPIs, fraud rules, charts, data dictionary, notebook & run tests:** `python src/04_analysis_charts.py && python src/05_build_data_dictionary.py && python src/06_build_notebook.py && python tests/test_pipeline.py`
5. **Launch interactive dashboard:** `streamlit run app/streamlit_app.py`

*(Note: On PowerShell 5.1, separate commands with `;` instead of `&&`.)*

## Data Source
- **Primary:** Fixed-seed (`SEED = 42`) synthetic INR-denominated credit card dataset generated by `src/01_generate_data.py` with realistic merchant categories, channels, cross-midnight velocity bursts, intentional data-quality errors, and **2.98% imbalanced fraud**.
- **Public Benchmark Alternatives:** [ULB Credit Card Fraud (Kaggle)](https://www.kaggle.com/datasets/mlg-ulb/creditcardfraud), [Sparkov Simulated Fraud Transactions (Kaggle)](https://www.kaggle.com/datasets/kartik2112/fraud-detection), and [PaySim Mobile Money (Kaggle)](https://www.kaggle.com/datasets/ealaxi/paysim1).

## Key Assumptions
- `is_fraud_label` represents historical ground truth strictly for evaluating detection precision and recall.
- Rule thresholds (`R1` ₹20,000 or 50% credit limit; `R2` ≤10 min velocity gap; `R3` 00:00–04:59 + High risk/international + ₹5,000; `R4` ≥800 km + card-not-present + ₹8,000) are calibrated for INR-scale retail card portfolios.
- No real cardholder PII is used.

## AI Usage Disclosure
An AI coding assistant was used to scaffold documentation templates, SQL conversion notes, plotting code, and test scripts. All code was executed locally in Python 3.14, reconciled across Python and SQLite with `0` mismatches, and verified by **10/10 passing automated tests**.

## Demo Link
`[Add your recorded 3-minute demo video link or Streamlit Cloud URL here]`
