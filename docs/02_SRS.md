# Software Requirements Specification (SRS)
## Credit Card Transaction and Fraud Pattern Analysis

**Document ID:** `docs/02_SRS.md`  
**Version:** 1.0  
**Project No.:** 7 (Banking and Finance)

---

## 1. Introduction
### 1.1 Purpose
This Software Requirements Specification defines the functional, non-functional, data, and acceptance requirements for the **Credit Card Transaction and Fraud Pattern Analysis** analytics pipeline and dashboard system.

### 1.2 Scope
The system ingests raw credit card transaction CSV files, cleans and audits data-quality errors, loads a normalized star schema into a relational database (SQLite for automated execution, Oracle SQL scripts provided for enterprise parity), applies 4 explainable fraud-detection rules plus SQL window-function velocity checks, produces static charts and an interactive Streamlit dashboard, documents Power BI setup, and verifies accuracy with automated tests.

## 2. Overall Description
### 2.1 Users & Stakeholders
- **Fraud Analyst / Risk Officer:** Reviews flagged transactions, risk bands, precision/recall trade-offs, and regional/category spikes.
- **Faculty Evaluator / Viva Examiner:** Verifies schema design, Oracle SQL proficiency, cleaning audit logs, reconciliation tests, and insights.
- **Student Developer:** Runs the reproducible pipeline end-to-end and maintains documentation in GitHub.

### 2.2 Assumptions
- Transactions are INR-denominated synthetic records generated with fixed seed `42` for reproducibility.
- `is_fraud_label` represents known historical ground truth used strictly for evaluating rule-engine accuracy.
- A 10-minute threshold is used for rapid velocity bursts (`R2`).
- Cross-border and high-risk category transactions occurring between `00:00` and `04:59` are higher risk than daytime domestic transactions.

### 2.3 Constraints
- No real cardholder PII is used.
- Must run locally on standard Windows/Linux laptops without paid cloud databases (SQLite executes locally; Oracle SQL DDL/queries/views are provided separately for Oracle 19c/21c/XE).
- Zero silently dropped records during data cleaning.

## 3. Functional Requirements
| ID | Requirement | Priority |
|---|---|---|
| **FR1** | The system shall generate reproducible raw CSV files (`customers`, `merchants`, `channels`, `transactions`) with fixed seed `42` and intentional data-quality errors. | High |
| **FR2** | The system shall clean duplicates, mixed timestamp formats, casing/whitespace issues, missing values, and invalid numeric ranges (`amount <= 0`, sentinel amounts, negative distance, invalid age). | High |
| **FR3** | The system shall record every cleaning rule and exact affected row count in `reports/data_quality_log.csv`. | High |
| **FR4** | The system shall define and load a 5-table star schema (`dim_date`, `dim_customer`, `dim_merchant`, `dim_channel`, `fact_transactions`) with primary keys, foreign keys, and CHECK constraints. | High |
| **FR5** | The system shall execute 7 analytical SQL queries including `JOIN`, `GROUP BY`, `CASE`, and window function `LAG()` for velocity checks (and provide Oracle SQL equivalents + views). | High |
| **FR6** | The system shall evaluate 4 transparent fraud rules (`R1` High Amount, `R2` Velocity ≤10 min, `R3` Late-Night High-Risk, `R4` Geo Card-Not-Present Anomaly) in both Python and SQL. | High |
| **FR7** | The system shall compute Precision, Recall, F1, and False Positive Rate against `is_fraud_label` for every rule individually and combined (`1+ Rules` vs `2+ Rules`). | High |
| **FR8** | The system shall save KPIs to `reports/kpis.json` and generate 4 publication-ready PNG charts in `reports/charts/`. | Medium |
| **FR9** | The system shall provide an interactive Streamlit dashboard (`app/streamlit_app.py`) with sidebar filters, 4 KPI tiles, 3 charts, and a flagged-transactions drill-down table. | High |
| **FR10** | The system shall run automated tests (`tests/test_pipeline.py`) checking keys, nulls, ranges, referential integrity, SQL-vs-Python reconciliation, midnight bursts, and imbalanced class checks. | High |
| **FR11** | The system shall include a complete Power BI Desktop implementation guide (`docs/PowerBI_Guide.md`) covering star-schema relationships, DAX measures, and a 3-page layout. | Medium |

## 4. Non-Functional Requirements
| ID | Category | Requirement | How It Is Measured |
|---|---|---|---|
| **NFR1** | Reproducibility | Re-running `src/01_generate_data.py` produces identical datasets and KPIs. | Fixed `SEED = 42` yields exact matching row counts and totals across runs. |
| **NFR2** | Data Integrity | Zero duplicate PKs, zero orphan FKs, zero missing required fields after cleaning. | Automated checks `T01`, `T02`, and `T04` in `tests/test_pipeline.py` pass. |
| **NFR3** | Accuracy / Parity | Python pandas totals and confusion matrices exactly match SQL outputs. | `T05` (`diff < 0.01`) and `T06` (`0 mismatches`) pass. |
| **NFR4** | Performance | Complete end-to-end pipeline runs in under 60 seconds locally on ~12,000 rows. | Measured wall-clock runtime of scripts `01`–`04` + tests. |
| **NFR5** | Maintainability | Modular scripts with docstrings, clean folder layout, and clear SQL comments marking Oracle differences. | Code structure inspection + `README.md` 5-step run guide. |
| **NFR6** | Usability | Dashboard filters respond interactively and charts have clear titles, axis labels, and legends. | Visual inspection of `reports/charts/*.png` and Streamlit UI. |
| **NFR7** | Auditability | Every row exclusion or imputation is explicitly logged with rule description and row count. | Verified via `reports/data_quality_log.csv` (`T10`). |

## 5. Data Requirements
- **Minimum Entities:** 1 Fact table (`fact_transactions`, ~12,000 clean rows) + 4 Dimension tables (`dim_date`, `dim_customer`, `dim_merchant`, `dim_channel`).
- **Required Edge Cases:** Class imbalance (1%–10% fraud rate), duplicate transaction IDs, negative/zero/sentinel amounts, mixed timestamp strings, and cross-midnight velocity pairs (`23:55–23:59` → `00:01–00:08`).

## 6. Acceptance Criteria
1. All **10 automated tests** in `tests/test_pipeline.py` report `PASS`.
2. At least **3 fraud rules** implemented (we implement **4**).
3. Flagged counts are compared against labelled fraud with **Precision and Recall** reported in `kpis.json`, SQL results, notebook, charts, dashboard, and report.
4. Both **SQLite** and **Oracle SQL** scripts (`sql/schema.sql`, `sql/queries.sql`, `sql/oracle_schema.sql`, `sql/oracle_queries.sql`) are delivered.
5. `docs/Data_Dictionary.xlsx`, `docs/01_Synopsis.md`, `docs/02_SRS.md`, `docs/03_Report.md`, `docs/PowerBI_Guide.md`, `docs/Viva_Prep.md`, and `README.md` are complete and cite real computed numbers.
