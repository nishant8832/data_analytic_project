"""
src/02_clean_data.py
--------------------
Reads raw CSV files from data/raw/, applies explicit, auditable data-cleaning
rules, writes cleaned star-schema CSV files to data/clean/, and logs EVERY rule
and affected row count to reports/data_quality_log.csv.

No rows are silently dropped: every deletion, imputation, standardization, or
parsing fix is recorded with issue, rule_applied, and rows_affected.
"""

from __future__ import annotations

from datetime import datetime
from pathlib import Path

import numpy as np
import pandas as pd

ROOT_DIR = Path(__file__).resolve().parent.parent
RAW_DIR = ROOT_DIR / "data" / "raw"
CLEAN_DIR = ROOT_DIR / "data" / "clean"
REPORTS_DIR = ROOT_DIR / "reports"


def parse_mixed_timestamp(val: object) -> pd.Timestamp | pd.NaT:
    if pd.isna(val):
        return pd.NaT
    s = str(val).strip()
    for fmt in ("%Y-%m-%d %H:%M:%S", "%d-%m-%Y %H:%M:%S", "%Y/%m/%d %H:%M:%S"):
        try:
            return pd.Timestamp(datetime.strptime(s, fmt))
        except ValueError:
            continue
    return pd.to_datetime(s, errors="coerce")


def build_dim_date(txns: pd.DataFrame) -> pd.DataFrame:
    min_d = txns["txn_dt"].min().normalize()
    max_d = txns["txn_dt"].max().normalize()
    dates = pd.date_range(min_d, max_d, freq="D")
    return pd.DataFrame(
        {
            "date_key": dates.strftime("%Y%m%d").astype(int),
            "full_date": dates.strftime("%Y-%m-%d"),
            "year": dates.year,
            "quarter": dates.quarter,
            "month": dates.month,
            "month_name": dates.strftime("%b"),
            "day_of_week": dates.strftime("%A"),
            "is_weekend": (dates.dayofweek >= 5).astype(int),
        }
    )


def main() -> None:
    CLEAN_DIR.mkdir(parents=True, exist_ok=True)
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)

    log_rows: list[dict[str, object]] = []

    def log(table: str, issue: str, rule_applied: str, rows_affected: int) -> None:
        log_rows.append(
            {
                "table": table,
                "issue": issue,
                "rule_applied": rule_applied,
                "rows_affected": int(rows_affected),
            }
        )

    # ------------------------------------------------------------------
    # 1. Clean dim_channel
    # ------------------------------------------------------------------
    ch = pd.read_csv(RAW_DIR / "channels_raw.csv")
    ch["channel_name"] = ch["channel_name"].astype(str).str.strip()
    ch = ch.sort_values("channel_key").reset_index(drop=True)
    log("dim_channel", "Schema verification", "Trim channel names and preserve 6 valid channels", 0)

    # ------------------------------------------------------------------
    # 2. Clean dim_customer
    # ------------------------------------------------------------------
    cust = pd.read_csv(RAW_DIR / "customers_raw.csv")
    dup_c = int(cust.duplicated(subset=["customer_id"], keep="first").sum())
    cust = cust.drop_duplicates(subset=["customer_id"], keep="first").copy()
    log("dim_customer", "Duplicate customer IDs", "Keep first record per customer_id and remove exact duplicates", dup_c)

    # Standardize gender
    raw_g = cust["gender"].copy()
    cust["gender"] = (
        cust["gender"]
        .astype(str)
        .str.strip()
        .str.lower()
        .map({"f": "Female", "female": "Female", "m": "Male", "male": "Male", "other": "Other"})
    )
    changed_g = int(((raw_g.notna()) & (raw_g.astype(str) != cust["gender"].astype(str))).sum())
    missing_g = int(cust["gender"].isna().sum())
    cust["gender"] = cust["gender"].fillna("Other")
    log("dim_customer", "Inconsistent gender casing/codes", "Map f/female->Female, m/male->Male, trim whitespace", changed_g)
    log("dim_customer", "Missing gender values", "Impute missing gender as 'Other' to avoid dropping customers", missing_g)

    # Standardize home_region
    raw_hr = cust["home_region"].astype(str)
    cust["home_region"] = cust["home_region"].astype(str).str.strip().str.title()
    changed_hr = int((raw_hr != cust["home_region"]).sum())
    log("dim_customer", "Inconsistent region casing/whitespace", "Strip whitespace and convert home_region to Title Case", changed_hr)

    # Clean age (missing or outside [18, 100])
    cust["age"] = pd.to_numeric(cust["age"], errors="coerce")
    bad_age_mask = cust["age"].isna() | (cust["age"] < 18) | (cust["age"] > 100)
    bad_age_count = int(bad_age_mask.sum())
    median_age = int(round(cust.loc[~bad_age_mask, "age"].median()))
    cust.loc[bad_age_mask, "age"] = median_age
    cust["age"] = cust["age"].astype(int)
    log("dim_customer", "Missing or invalid age (<18 or >100)", f"Replace with valid median age ({median_age})", bad_age_count)

    cust = cust.sort_values("customer_key").reset_index(drop=True)

    # ------------------------------------------------------------------
    # 3. Clean dim_merchant
    # ------------------------------------------------------------------
    merch = pd.read_csv(RAW_DIR / "merchants_raw.csv")
    raw_cat = merch["category"].astype(str)
    merch["category"] = merch["category"].astype(str).str.strip().str.title()
    changed_cat = int((raw_cat != merch["category"]).sum())
    log("dim_merchant", "Inconsistent category casing/whitespace", "Strip whitespace and convert category to Title Case", changed_cat)

    missing_city = int(merch["merchant_city"].isna().sum())
    merch["merchant_city"] = merch["merchant_city"].fillna("Unknown")
    log("dim_merchant", "Missing merchant_city", "Impute missing merchant_city with 'Unknown'", missing_city)

    merch = merch.sort_values("merchant_key").reset_index(drop=True)

    # ------------------------------------------------------------------
    # 4. Clean fact_transactions
    # ------------------------------------------------------------------
    tx = pd.read_csv(RAW_DIR / "transactions_raw.csv")

    # 4a. Remove exact duplicate transaction_id rows
    dup_tx = int(tx.duplicated(subset=["transaction_id"], keep="first").sum())
    tx = tx.drop_duplicates(subset=["transaction_id"], keep="first").copy()
    log("fact_transactions", "Duplicate transactions", "Keep first row per transaction_id and remove duplicates", dup_tx)

    # 4b. Parse mixed timestamp formats into ISO YYYY-MM-DD HH:MM:SS
    raw_ts_str = tx["txn_timestamp"].astype(str)
    iso_mask = raw_ts_str.str.match(r"^\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}$")
    mixed_ts_count = int((~iso_mask).sum())
    tx["txn_dt"] = tx["txn_timestamp"].apply(parse_mixed_timestamp)
    unparseable_ts = int(tx["txn_dt"].isna().sum())
    if unparseable_ts > 0:
        tx = tx[tx["txn_dt"].notna()].copy()
    log("fact_transactions", "Mixed timestamp formats", "Parse DD-MM-YYYY and YYYY/MM/DD timestamps to ISO format", mixed_ts_count)
    log("fact_transactions", "Unparseable timestamps", "Drop rows with invalid/unparseable timestamp strings", unparseable_ts)

    # 4c. Handle invalid amounts (<=0 or sentinel >= 1,000,000)
    tx["amount"] = pd.to_numeric(tx["amount"], errors="coerce")
    neg_amt_mask = tx["amount"] < 0
    neg_amt_cnt = int(neg_amt_mask.sum())
    # Negative amounts represent sign-flip errors; take absolute value only?
    # Better for auditability: drop invalid amount rows (<=0 or sentinel >= 1,000,000) and log exact count!
    zero_amt_cnt = int((tx["amount"] == 0).sum())
    sentinel_amt_cnt = int((tx["amount"] >= 1_000_000).sum())
    null_amt_cnt = int(tx["amount"].isna().sum())
    invalid_amt_mask = tx["amount"].isna() | (tx["amount"] <= 0) | (tx["amount"] >= 1_000_000)
    tx = tx.loc[~invalid_amt_mask].copy()
    log("fact_transactions", "Negative amount values", "Exclude rows with amount < 0 from analytical totals", neg_amt_cnt)
    log("fact_transactions", "Zero amount values", "Exclude rows with amount == 0 (invalid charge)", zero_amt_cnt)
    log("fact_transactions", "Sentinel/extreme amount (>=1,000,000)", "Exclude sentinel outlier errors >= 1,000,000", sentinel_amt_cnt)
    if null_amt_cnt > 0:
        log("fact_transactions", "Null amount values", "Exclude rows with missing amount", null_amt_cnt)

    # 4d. Standardize status & fill missing
    raw_st = tx["status"].copy()
    tx["status"] = tx["status"].apply(lambda v: str(v).strip().title() if pd.notna(v) else np.nan)
    changed_st = int(((raw_st.notna()) & (raw_st.astype(str) != tx["status"].astype(str))).sum())
    miss_st = int(tx["status"].isna().sum())
    tx["status"] = tx["status"].fillna("Approved")
    tx.loc[~tx["status"].isin(["Approved", "Declined"]), "status"] = "Approved"
    log("fact_transactions", "Inconsistent status casing/whitespace", "Trim whitespace and convert status to Title Case", changed_st)
    log("fact_transactions", "Missing status values", "Impute missing status with mode ('Approved')", miss_st)

    # 4e. Standardize txn_region & fill missing from merchant_region
    raw_tr = tx["txn_region"].copy()
    tx["txn_region"] = tx["txn_region"].apply(lambda v: str(v).strip().title() if pd.notna(v) else np.nan)
    changed_tr = int(((raw_tr.notna()) & (raw_tr.astype(str) != tx["txn_region"].astype(str))).sum())
    miss_tr = int(tx["txn_region"].isna().sum())
    merch_reg_map = merch.set_index("merchant_key")["merchant_region"]
    tx["txn_region"] = tx["txn_region"].fillna(tx["merchant_key"].map(merch_reg_map))
    log("fact_transactions", "Inconsistent txn_region casing/whitespace", "Trim whitespace and convert txn_region to Title Case", changed_tr)
    log("fact_transactions", "Missing txn_region values", "Impute missing txn_region from matched dim_merchant.merchant_region", miss_tr)

    # 4f. Fix negative / missing distance_from_home_km using median by is_international
    tx["distance_from_home_km"] = pd.to_numeric(tx["distance_from_home_km"], errors="coerce")
    neg_dist_cnt = int((tx["distance_from_home_km"] < 0).sum())
    miss_dist_cnt = int(tx["distance_from_home_km"].isna().sum())
    tx.loc[tx["distance_from_home_km"] < 0, "distance_from_home_km"] = np.nan
    for intl_flag in (0, 1):
        sub_med = round(float(tx.loc[tx["is_international"] == intl_flag, "distance_from_home_km"].median()), 2)
        mask = (tx["is_international"] == intl_flag) & tx["distance_from_home_km"].isna()
        tx.loc[mask, "distance_from_home_km"] = sub_med
    log("fact_transactions", "Negative distance_from_home_km", "Replace negative distances with median by domestic/international", neg_dist_cnt)
    log("fact_transactions", "Missing distance_from_home_km", "Impute missing distances with median by domestic/international", miss_dist_cnt)

    # 4g. Build derived star-schema columns
    tx = tx.sort_values(["txn_dt", "transaction_id"]).reset_index(drop=True)
    tx["txn_key"] = np.arange(1, len(tx) + 1)
    tx["date_key"] = tx["txn_dt"].dt.strftime("%Y%m%d").astype(int)
    tx["txn_timestamp"] = tx["txn_dt"].dt.strftime("%Y-%m-%d %H:%M:%S")
    tx["txn_hour"] = tx["txn_dt"].dt.hour.astype(int)
    tx["amount"] = tx["amount"].round(2)
    tx["distance_from_home_km"] = tx["distance_from_home_km"].round(2)

    dim_date = build_dim_date(tx)

    fact_cols = [
        "txn_key",
        "transaction_id",
        "date_key",
        "customer_key",
        "merchant_key",
        "channel_key",
        "txn_timestamp",
        "txn_hour",
        "amount",
        "status",
        "txn_region",
        "is_international",
        "distance_from_home_km",
        "is_fraud_label",
    ]
    fact = tx[fact_cols].copy()

    # Save cleaned CSVs
    dim_date.to_csv(CLEAN_DIR / "dim_date.csv", index=False)
    cust.to_csv(CLEAN_DIR / "dim_customer.csv", index=False)
    merch.to_csv(CLEAN_DIR / "dim_merchant.csv", index=False)
    ch.to_csv(CLEAN_DIR / "dim_channel.csv", index=False)
    fact.to_csv(CLEAN_DIR / "fact_transactions.csv", index=False)

    # Save data quality audit log
    dq_log = pd.DataFrame(log_rows)
    dq_log.to_csv(REPORTS_DIR / "data_quality_log.csv", index=False)

    print("Cleaning completed successfully!")
    print(f"  dim_date.csv          : {len(dim_date):,} rows")
    print(f"  dim_customer.csv      : {len(cust):,} rows")
    print(f"  dim_merchant.csv      : {len(merch):,} rows")
    print(f"  dim_channel.csv       : {len(ch):,} rows")
    print(f"  fact_transactions.csv : {len(fact):,} rows (fraud: {int(fact['is_fraud_label'].sum()):,})")
    print(f"  Total amount (clean)  : {fact['amount'].sum():,.2f}")
    print(f"  Data quality log      : {REPORTS_DIR / 'data_quality_log.csv'} ({len(dq_log)} rules)")


if __name__ == "__main__":
    main()
