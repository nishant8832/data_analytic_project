"""
tests/test_pipeline.py
----------------------
Automated data-quality, referential-integrity, cross-tool reconciliation,
and fraud-rule verification tests (Prompt P15 + Project #7 Test Cases).

Prints PASS/FAIL per test case and writes reports/test_results.csv.
"""

from __future__ import annotations

import json
import sqlite3
import sys
from pathlib import Path

import pandas as pd

ROOT_DIR = Path(__file__).resolve().parent.parent
CLEAN_DIR = ROOT_DIR / "data" / "clean"
REPORTS_DIR = ROOT_DIR / "reports"
DB_PATH = ROOT_DIR / "data" / "fraud_analytics.db"


def main() -> None:
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)

    dim_date = pd.read_csv(CLEAN_DIR / "dim_date.csv")
    dim_cust = pd.read_csv(CLEAN_DIR / "dim_customer.csv")
    dim_merch = pd.read_csv(CLEAN_DIR / "dim_merchant.csv")
    dim_ch = pd.read_csv(CLEAN_DIR / "dim_channel.csv")
    fact = pd.read_csv(CLEAN_DIR / "fact_transactions.csv")
    scored = pd.read_csv(CLEAN_DIR / "fact_transactions_scored.csv")
    kpis = json.loads((REPORTS_DIR / "kpis.json").read_text(encoding="utf-8"))

    conn = sqlite3.connect(DB_PATH)
    results: list[dict[str, str]] = []

    def record(test_id: str, test_name: str, passed: bool, details: str) -> None:
        status = "PASS" if passed else "FAIL"
        results.append(
            {
                "test_id": test_id,
                "test_name": test_name,
                "status": status,
                "details": details,
            }
        )
        print(f"[{status}] {test_id}: {test_name} -- {details}")

    try:
        # T01: No duplicate primary/business keys
        dup_pk = (
            fact["txn_key"].duplicated().sum()
            + fact["transaction_id"].duplicated().sum()
            + dim_cust["customer_id"].duplicated().sum()
            + dim_merch["merchant_id"].duplicated().sum()
            + dim_date["date_key"].duplicated().sum()
            + dim_ch["channel_key"].duplicated().sum()
        )
        record("T01", "No duplicate keys across all tables", dup_pk == 0, f"duplicate_count={int(dup_pk)}")

        # T02: No missing required fields in fact_transactions
        req_cols = [
            "txn_key", "transaction_id", "date_key", "customer_key", "merchant_key",
            "channel_key", "txn_timestamp", "txn_hour", "amount", "status",
            "txn_region", "is_international", "distance_from_home_km", "is_fraud_label",
        ]
        null_cnt = int(fact[req_cols].isna().sum().sum())
        record("T02", "No missing required fields in fact table", null_cnt == 0, f"null_count={null_cnt}")

        # T03: Valid value ranges
        bad_ranges = (
            (fact["amount"] <= 0).sum()
            + (~fact["txn_hour"].between(0, 23)).sum()
            + (fact["distance_from_home_km"] < 0).sum()
            + (~fact["is_fraud_label"].isin([0, 1])).sum()
            + (~fact["is_international"].isin([0, 1])).sum()
            + (~dim_cust["age"].between(18, 100)).sum()
            + (dim_cust["credit_limit"] <= 0).sum()
        )
        record("T03", "Valid numeric & flag ranges", bad_ranges == 0, f"invalid_values={int(bad_ranges)}")

        # T04: Referential integrity (every fact FK matches a dimension PK)
        orphan_date = int((~fact["date_key"].isin(dim_date["date_key"])).sum())
        orphan_cust = int((~fact["customer_key"].isin(dim_cust["customer_key"])).sum())
        orphan_merch = int((~fact["merchant_key"].isin(dim_merch["merchant_key"])).sum())
        orphan_ch = int((~fact["channel_key"].isin(dim_ch["channel_key"])).sum())
        orphans = orphan_date + orphan_cust + orphan_merch + orphan_ch
        record(
            "T04",
            "Referential integrity (fact -> all dimensions)",
            orphans == 0,
            f"orphans(date={orphan_date}, cust={orphan_cust}, merch={orphan_merch}, ch={orphan_ch})",
        )

        # T05: Python row count & total amount match SQLite totals
        py_cnt = int(len(fact))
        py_sum = round(float(fact["amount"].sum()), 2)
        sql_cnt, sql_sum = conn.execute(
            "SELECT COUNT(*), ROUND(SUM(amount), 2) FROM fact_transactions"
        ).fetchone()
        cnt_ok = py_cnt == int(sql_cnt)
        sum_diff = abs(py_sum - float(sql_sum))
        record(
            "T05",
            "Python total equals SQL total",
            cnt_ok and sum_diff < 0.01,
            f"py=({py_cnt}, {py_sum:.2f}) vs sql=({sql_cnt}, {float(sql_sum):.2f}), diff={sum_diff:.4f}",
        )

        # T06: SQL rule-engine confusion matrix matches Python rule engine exactly
        sql_rules = pd.read_csv(REPORTS_DIR / "sql_results" / "q6_rule_engine_confusion_matrix.csv")
        mismatches = 0
        for _, row in sql_rules.iterrows():
            rname = row["rule_name"]
            py_m = kpis["rule_metrics"][rname]
            if (int(row["tp"]), int(row["fp"]), int(row["fn"]), int(row["tn"])) != (
                py_m["tp"], py_m["fp"], py_m["fn"], py_m["tn"]
            ):
                mismatches += 1
        record(
            "T06",
            "Python & SQL fraud-rule confusion matrices agree",
            mismatches == 0,
            f"rule_mismatches={mismatches} of {len(sql_rules)}",
        )

        # T07: Imbalanced class check (fraud rate between 1% and 10%)
        fraud_rate = 100.0 * float(fact["is_fraud_label"].mean())
        record(
            "T07",
            "Imbalanced fraud class realistic (1%-10%)",
            1.0 <= fraud_rate <= 10.0,
            f"fraud_rate={fraud_rate:.2f}% ({int(fact['is_fraud_label'].sum())}/{len(fact)})",
        )

        # T08: Midnight velocity edge case properly detected by SQL LAG()
        sql_vel = pd.read_csv(REPORTS_DIR / "sql_results" / "q5_velocity_window_lag.csv")
        midnight_sql = int((sql_vel["crossed_midnight"] == 1).sum())
        midnight_py = int((scored["crossed_midnight_burst"] == 1).sum())
        record(
            "T08",
            "Cross-midnight velocity bursts detected & reconciled",
            midnight_sql > 0 and midnight_sql == midnight_py,
            f"sql_midnight={midnight_sql}, py_midnight={midnight_py}",
        )

        # T09: Acceptance criteria (>= 3 rules, precision & recall reported)
        rule_keys = [k for k in kpis["rule_metrics"] if k.startswith("R")]
        comb = kpis["rule_metrics"]["Combined_Any_Rule"]
        ok_ac = (
            len(rule_keys) >= 3
            and "precision_pct" in comb
            and "recall_pct" in comb
            and comb["recall_pct"] > 50.0
        )
        record(
            "T09",
            "Acceptance criteria: >=3 rules & precision/recall reported",
            ok_ac,
            f"rules={len(rule_keys)}, combined_precision={comb['precision_pct']}%, combined_recall={comb['recall_pct']}%",
        )

        # T10: Data quality log exists and documents cleaning rules
        dq_log = pd.read_csv(REPORTS_DIR / "data_quality_log.csv")
        dq_ok = len(dq_log) >= 8 and int(dq_log["rows_affected"].sum()) > 0
        record(
            "T10",
            "Data quality log documents applied fixes",
            dq_ok,
            f"rules_logged={len(dq_log)}, total_rows_affected={int(dq_log['rows_affected'].sum())}",
        )
    finally:
        conn.close()

    res_df = pd.DataFrame(results)
    out_csv = REPORTS_DIR / "test_results.csv"
    res_df.to_csv(out_csv, index=False)

    passed_cnt = int((res_df["status"] == "PASS").sum())
    total_cnt = len(res_df)
    print(f"\nSummary: {passed_cnt}/{total_cnt} tests PASSED -> saved to {out_csv}")
    if passed_cnt != total_cnt:
        sys.exit(1)


if __name__ == "__main__":
    main()
