"""
src/06_build_notebook.py
------------------------
Generates notebooks/Analysis.ipynb (Prompt P10) where EVERY code cell is
preceded by a clear markdown cell explaining WHAT it does and WHY, ending
with data-backed insights and recommendations citing real numbers from
reports/kpis.json.
"""

from __future__ import annotations

import json
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
REPORTS_DIR = ROOT_DIR / "reports"
NB_PATH = ROOT_DIR / "notebooks" / "Analysis.ipynb"


def md_cell(text: str) -> dict:
    return {
        "cell_type": "markdown",
        "metadata": {},
        "source": [line + "\n" for line in text.strip("\n").split("\n")],
    }


def code_cell(code: str) -> dict:
    return {
        "cell_type": "code",
        "execution_count": None,
        "metadata": {},
        "outputs": [],
        "source": [line + "\n" for line in code.strip("\n").split("\n")],
    }


def main() -> None:
    NB_PATH.parent.mkdir(parents=True, exist_ok=True)
    kpis_path = REPORTS_DIR / "kpis.json"
    dq_summary = "Run src/02_clean_data.py and src/04_analysis_charts.py to populate live numbers."

    if kpis_path.exists():
        k = json.loads(kpis_path.read_text(encoding="utf-8"))
        c_any = k["rule_metrics"]["Combined_Any_Rule"]
        c_2p = k["rule_metrics"]["Combined_2Plus_Rules"]
        r2 = k["rule_metrics"]["R2_Velocity_10min"]
        insights_md = f"""## 7. Key Insights & Actionable Recommendations

Based on our verified dataset of **{k['total_transactions']:,} transactions** worth **₹{k['total_amount']:,.2f}**:

### Key Findings
1. **Severe Value Concentration in Fraud:** Labelled fraud represents **{k['fraud_rate_pct']:.2f}%** of transactions ({k['labelled_fraud_count']:,} txns) but accounts for **{k['fraud_value_share_pct']:.2f}%** of total transaction value (₹{k['fraud_amount']:,.2f}). The average fraudulent ticket is **₹{k['avg_fraud_ticket']:,.2f}** vs. overall average **₹{k['avg_amount']:,.2f}**.
2. **Peak Risk Window (Late Night 00:00–04:59):** **{k['late_night_fraud_share_pct']:.2f}%** of all labelled fraud occurs between midnight and 4:59 AM, when genuine cardholder volume is lowest.
3. **Top Geographic & Category Risk:** **{k['top_risk_region']}** carries the highest regional fraud rate (**{k['top_risk_region_fraud_rate_pct']:.2f}%**), and **{k['top_risk_category']}** leads merchant categories (**{k['top_risk_category_fraud_rate_pct']:.2f}%**).
4. **Midnight Velocity Edge Case Verified:** Using SQL `LAG()` on full timestamps detected **{k['midnight_velocity_bursts_detected']}** cross-midnight velocity bursts (≤10 min across `23:59 → 00:02`), of which **{k['midnight_velocity_true_fraud']}** were true fraud. Standalone Rule R2 (`≤10 min`) achieved **{r2['precision_pct']:.2f}% precision** and **{r2['recall_pct']:.2f}% recall**.
5. **Precision–Recall Trade-Off:**
   - **Any-Rule Threshold (`1+ Rules`):** Catches **{c_any['recall_pct']:.2f}%** of fraud (TP={c_any['tp']}, FN={c_any['fn']}) at **{c_any['precision_pct']:.2f}% precision** (FP={c_any['fp']}).
   - **Strict Threshold (`2+ Rules`):** Boosts precision to **{c_2p['precision_pct']:.2f}%** (much fewer false alarms) while keeping recall at **{c_2p['recall_pct']:.2f}%**.

### Business Recommendations
- **Tiered Alerting Policy:** Auto-block or require step-up OTP for `High Risk (2+ Rules)` transactions (precision **{c_2p['precision_pct']:.2f}%**), and send `Medium Risk (1 Rule)` alerts to silent SMS/app confirmation to minimize customer friction.
- **Late-Night Geo Controls:** Tighten velocity and international spend limits during **00:00–04:59** on high-risk categories (starting with **{k['top_risk_category']}** and **{k['top_risk_region']}** traffic).
- **Timestamp-Aware Monitoring:** Never compute velocity checks inside daily partitions; always use full `TIMESTAMP` differences across midnight boundaries.
- **Future Enhancement:** Add a lightweight ML classifier (e.g., Logistic Regression / Random Forest with class weights) on top of these 4 rule features to catch subtle low-amount test frauds that bypass fixed thresholds."""
    else:
        insights_md = f"## 7. Key Insights & Recommendations\n\n{dq_summary}"

    cells = [
        md_cell("""# Credit Card Transaction and Fraud Pattern Analysis
**Project #7 | Domain:** Banking & Finance | **Stack:** Python (pandas, matplotlib), SQLite / Oracle SQL, Power BI / Streamlit

This notebook walks through data loading, data-quality auditing, star-schema verification, fraud-rule scoring, SQL reconciliation, and visual storytelling."""),

        md_cell("## 1. Load Libraries and Cleaned Datasets\n**What & Why:** Import analysis libraries and load the cleaned star-schema CSV files produced by `src/02_clean_data.py` so every metric runs on validated, duplicate-free data."),
        code_cell("""from pathlib import Path
import json
import sqlite3
import pandas as pd
import matplotlib.pyplot as plt

ROOT = Path.cwd().parent if Path.cwd().name == "notebooks" else Path.cwd()
CLEAN = ROOT / "data" / "clean"
REPORTS = ROOT / "reports"

fact = pd.read_csv(CLEAN / "fact_transactions.csv")
scored = pd.read_csv(CLEAN / "fact_transactions_scored.csv")
dq_log = pd.read_csv(REPORTS / "data_quality_log.csv")

print(f"Cleaned fact rows : {len(fact):,}")
print(f"Scored rows       : {len(scored):,}")
fact.head(5)"""),

        md_cell("## 2. Review the Data-Quality Audit Log\n**What & Why:** Verify that every duplicate, missing value, invalid amount, casing issue, and mixed timestamp injected into `data/raw/` was explicitly logged and handled without silently dropping rows."),
        code_cell("""dq_log"""),

        md_cell("## 3. Cross-Check Python Totals Against SQLite\n**What & Why:** Reconciliation confirms our Python pandas figures match the relational star-schema database (`data/fraud_analytics.db`) to the exact cent."),
        code_cell("""conn = sqlite3.connect(ROOT / "data" / "fraud_analytics.db")
sql_cnt, sql_sum, sql_fraud = conn.execute(
    "SELECT COUNT(*), ROUND(SUM(amount), 2), SUM(is_fraud_label) FROM fact_transactions"
).fetchone()
conn.close()

py_cnt = len(fact)
py_sum = round(float(fact["amount"].sum()), 2)
py_fraud = int(fact["is_fraud_label"].sum())

print(f"Python : count={py_cnt:,}, total=₹{py_sum:,.2f}, fraud={py_fraud:,}")
print(f"SQL    : count={sql_cnt:,}, total=₹{sql_sum:,.2f}, fraud={sql_fraud:,}")
assert py_cnt == sql_cnt and abs(py_sum - sql_sum) < 0.01 and py_fraud == sql_fraud
print("Reconciliation PASSED!")"""),

        md_cell("## 4. Fraud Distribution by Region & Merchant Category\n**What & Why:** Identify the highest-risk geographies and merchant categories so banks can prioritize targeted controls instead of blocking legitimate spend across the board."),
        code_cell("""region_summary = (
    scored.groupby("txn_region", as_index=False)
    .agg(
        txn_count=("transaction_id", "count"),
        fraud_count=("is_fraud_label", "sum"),
        fraud_amount=("amount", lambda s: s[scored.loc[s.index, "is_fraud_label"] == 1].sum()),
    )
)
region_summary["fraud_rate_pct"] = (100.0 * region_summary["fraud_count"] / region_summary["txn_count"]).round(2)
display(region_summary.sort_values("fraud_rate_pct", ascending=False))

cat_summary = (
    scored.groupby(["category", "risk_level"], as_index=False)
    .agg(
        txn_count=("transaction_id", "count"),
        fraud_count=("is_fraud_label", "sum"),
    )
)
cat_summary["fraud_rate_pct"] = (100.0 * cat_summary["fraud_count"] / cat_summary["txn_count"]).round(2)
cat_summary.sort_values("fraud_rate_pct", ascending=False)"""),

        md_cell("## 5. Rule Engine Evaluation (Precision, Recall & F1)\n**What & Why:** Evaluate all 4 fraud rules (`R1_High_Amount`, `R2_Velocity_10min`, `R3_LateNight_HighRisk`, `R4_Geo_CNP_Anomaly`) individually and combined (`Any Rule` vs. `2+ Rules`) against ground-truth `is_fraud_label`."),
        code_cell("""kpis = json.loads((REPORTS / "kpis.json").read_text(encoding="utf-8"))
metrics_df = pd.DataFrame(kpis["rule_metrics"]).T
metrics_df[["flagged", "tp", "fp", "fn", "tn", "precision_pct", "recall_pct", "f1_pct", "false_positive_rate_pct"]]"""),

        md_cell("## 6. Inspect Cross-Midnight Velocity Bursts\n**What & Why:** Midnight rollovers (`23:57 → 00:02`) are a classic bug if velocity checks reset per day. Here we inspect SQL `LAG()` detections that successfully bridged midnight."),
        code_cell("""sql_vel = pd.read_csv(REPORTS / "sql_results" / "q5_velocity_window_lag.csv")
midnight_bursts = sql_vel[sql_vel["crossed_midnight"] == 1]
print(f"Total <=10 min velocity alerts : {len(sql_vel)}")
print(f"Cross-midnight bursts detected : {len(midnight_bursts)} (true fraud: {int(midnight_bursts['is_fraud_label'].sum())})")
midnight_bursts.head(10)"""),

        md_cell("## 6b. Visualize Hourly Fraud Concentration\n**What & Why:** Confirm visually how late-night hours (`00:00–04:59`) show drastically higher fraud rates than daytime shopping hours."),
        code_cell("""hourly = (
    scored.groupby("txn_hour", as_index=False)
    .agg(txn_count=("transaction_id", "count"), fraud_count=("is_fraud_label", "sum"))
)
hourly["fraud_rate_pct"] = 100.0 * hourly["fraud_count"] / hourly["txn_count"]

plt.figure(figsize=(10, 4))
colors = ["#D9534F" if h <= 4 else "#1F4E78" for h in hourly["txn_hour"]]
plt.bar(hourly["txn_hour"], hourly["fraud_rate_pct"], color=colors)
plt.title("Fraud Rate by Hour of Day (Late-Night Window Highlighted)")
plt.xlabel("Hour of Day (0-23)")
plt.ylabel("Fraud Rate (%)")
plt.xticks(range(24))
plt.grid(axis="y", alpha=0.3, linestyle="--")
plt.tight_layout()
plt.show()"""),

        md_cell(insights_md),
    ]

    nb = {
        "cells": cells,
        "metadata": {
            "kernelspec": {
                "display_name": "Python 3",
                "language": "python",
                "name": "python3",
            },
            "language_info": {"name": "python", "version": "3.11"},
        },
        "nbformat": 4,
        "nbformat_minor": 5,
    }
    NB_PATH.write_text(json.dumps(nb, indent=2), encoding="utf-8")
    print(f"Notebook written: {NB_PATH} ({len(cells)} cells)")


if __name__ == "__main__":
    main()
