"""
src/01_generate_data.py
-----------------------
Generates a reproducible (fixed-seed) synthetic credit card transaction dataset
for Project #7: Credit Card Transaction and Fraud Pattern Analysis.

Outputs raw CSV files (with intentionally injected data-quality issues) into
data/raw/ so src/02_clean_data.py can demonstrate auditable, rule-based cleaning:
  - data/raw/customers_raw.csv
  - data/raw/merchants_raw.csv
  - data/raw/channels_raw.csv
  - data/raw/transactions_raw.csv

Injected data-quality issues (documented in reports/data_quality_log.csv later):
  1. Exact duplicate transaction rows (same transaction_id)
  2. Duplicate customer rows
  3. Missing values (age, gender, merchant_city, txn_region, distance_from_home_km, status)
  4. Invalid numeric values (negative/zero amounts, extreme sentinel amounts, invalid age,
     negative distance_from_home_km)
  5. Inconsistent text casing / extra whitespace (region, gender, category, status)
  6. Mixed timestamp formats (DD-MM-YYYY HH:MM:SS and YYYY/MM/DD HH:MM:SS alongside ISO)
  7. Midnight boundary edge cases (23:55-23:59 -> 00:01-00:08 velocity bursts)
  8. Realistic class imbalance (~3% labelled fraud)
"""

from __future__ import annotations

from datetime import datetime, timedelta
from pathlib import Path

import numpy as np
import pandas as pd

SEED = 42
N_CUSTOMERS = 400
N_MERCHANTS = 80
N_BASE_LEGIT = 11_640
N_BASE_FRAUD = 360  # 360 / 12000 = 3.0% imbalanced fraud class

ROOT_DIR = Path(__file__).resolve().parent.parent
RAW_DIR = ROOT_DIR / "data" / "raw"

REGIONS = ["North", "South", "East", "West", "Central"]
REGION_CITIES = {
    "North": ["Delhi", "Jaipur", "Chandigarh", "Lucknow"],
    "South": ["Bengaluru", "Chennai", "Hyderabad", "Kochi"],
    "East": ["Kolkata", "Bhubaneswar", "Patna", "Guwahati"],
    "West": ["Mumbai", "Pune", "Ahmedabad", "Surat"],
    "Central": ["Indore", "Bhopal", "Nagpur", "Raipur"],
    "International": ["Dubai", "Singapore", "London", "New York"],
}

CATEGORIES = [
    ("Grocery", "Low"),
    ("Utilities", "Low"),
    ("Pharmacy", "Low"),
    ("Fuel", "Low"),
    ("Dining", "Medium"),
    ("Entertainment", "Medium"),
    ("Travel", "Medium"),
    ("Online Shopping", "High"),
    ("Electronics", "High"),
    ("Jewelry", "High"),
]

FIRST_NAMES = [
    "Aarav", "Vivaan", "Aditya", "Vihaan", "Arjun", "Sai", "Rohan", "Kabir",
    "Ananya", "Diya", "Isha", "Kavya", "Meera", "Neha", "Priya", "Riya",
    "Siddharth", "Karan", "Dev", "Tanvi", "Sneha", "Pooja", "Vikram", "Nikhil",
]
LAST_NAMES = [
    "Sharma", "Verma", "Patel", "Reddy", "Nair", "Iyer", "Gupta", "Mehta",
    "Joshi", "Kulkarni", "Deshmukh", "Singh", "Rao", "Das", "Chatterjee", "Bansal",
]

CARD_TIERS = [
    ("Classic", 50_000, 120_000, 0.42),
    ("Gold", 120_000, 250_000, 0.30),
    ("Platinum", 250_000, 500_000, 0.20),
    ("Signature", 500_000, 1_000_000, 0.08),
]


def build_channels() -> pd.DataFrame:
    rows = [
        (1, "POS Chip", 1),
        (2, "Contactless", 1),
        (3, "ATM", 1),
        (4, "Online Web", 0),
        (5, "Mobile App", 0),
        (6, "International Online", 0),
    ]
    return pd.DataFrame(rows, columns=["channel_key", "channel_name", "is_card_present"])


def build_customers(rng: np.random.Generator) -> pd.DataFrame:
    tier_names = [t[0] for t in CARD_TIERS]
    tier_probs = [t[3] for t in CARD_TIERS]
    tier_limits = {t[0]: (t[1], t[2]) for t in CARD_TIERS}

    rows = []
    start_open = datetime(2019, 1, 1)
    for i in range(1, N_CUSTOMERS + 1):
        region = str(rng.choice(REGIONS, p=[0.24, 0.23, 0.16, 0.25, 0.12]))
        city = str(rng.choice(REGION_CITIES[region]))
        tier = str(rng.choice(tier_names, p=tier_probs))
        lo, hi = tier_limits[tier]
        limit = round(float(rng.uniform(lo, hi)) / 5000) * 5000
        open_date = (start_open + timedelta(days=int(rng.integers(0, 2000)))).strftime("%Y-%m-%d")
        rows.append(
            {
                "customer_key": i,
                "customer_id": f"CUST{i:04d}",
                "customer_name": f"{rng.choice(FIRST_NAMES)} {rng.choice(LAST_NAMES)}",
                "age": int(rng.integers(21, 68)),
                "gender": str(rng.choice(["Female", "Male", "Other"], p=[0.47, 0.51, 0.02])),
                "home_region": region,
                "home_city": city,
                "card_tier": tier,
                "credit_limit": float(limit),
                "account_open_date": open_date,
            }
        )
    return pd.DataFrame(rows)


def build_merchants(rng: np.random.Generator) -> pd.DataFrame:
    rows = []
    cat_names = [c[0] for c in CATEGORIES]
    cat_risk = dict(CATEGORIES)
    merchant_regions = REGIONS + ["International"]
    region_probs = [0.20, 0.20, 0.14, 0.22, 0.10, 0.14]

    for i in range(1, N_MERCHANTS + 1):
        # Guarantee each category has multiple merchants
        cat = cat_names[(i - 1) % len(cat_names)]
        region = str(rng.choice(merchant_regions, p=region_probs))
        city = str(rng.choice(REGION_CITIES[region]))
        rows.append(
            {
                "merchant_key": i,
                "merchant_id": f"MRC{i:03d}",
                "merchant_name": f"{cat.split()[0]} Hub {city} #{i:02d}",
                "category": cat,
                "merchant_region": region,
                "merchant_city": city,
                "risk_level": cat_risk[cat],
            }
        )
    return pd.DataFrame(rows)


def _random_timestamp(rng: np.random.Generator, hour_probs: np.ndarray) -> datetime:
    # Mild seasonal surge in Oct-Dec (festive shopping)
    month_probs = np.array([0.075, 0.070, 0.078, 0.075, 0.078, 0.076,
                            0.080, 0.082, 0.084, 0.098, 0.102, 0.102])
    month_probs /= month_probs.sum()
    month = int(rng.choice(np.arange(1, 13), p=month_probs))
    days_in_month = [31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31][month - 1]
    day = int(rng.integers(1, days_in_month + 1))
    hour = int(rng.choice(np.arange(24), p=hour_probs))
    minute = int(rng.integers(0, 60))
    second = int(rng.integers(0, 60))
    return datetime(2025, month, day, hour, minute, second)


def build_transactions(
    customers: pd.DataFrame,
    merchants: pd.DataFrame,
    rng: np.random.Generator,
) -> pd.DataFrame:
    # Legitimate hour distribution (peaks during daytime/evening)
    legit_hours = np.array([
        0.008, 0.005, 0.004, 0.004, 0.006, 0.012,
        0.025, 0.040, 0.055, 0.062, 0.065, 0.068,
        0.065, 0.060, 0.058, 0.062, 0.068, 0.072,
        0.075, 0.070, 0.055, 0.032, 0.018, 0.011,
    ])
    legit_hours /= legit_hours.sum()

    # Fraud hour distribution (heavy concentration in late night 00:00-04:59)
    fraud_hours = np.array([
        0.13, 0.12, 0.11, 0.10, 0.08, 0.03,
        0.015, 0.015, 0.015, 0.02, 0.02, 0.025,
        0.025, 0.025, 0.025, 0.025, 0.03, 0.03,
        0.03, 0.03, 0.03, 0.025, 0.025, 0.025,
    ])
    fraud_hours /= fraud_hours.sum()

    cust_map = customers.set_index("customer_key").to_dict("index")
    merch_by_risk = {
        "Low": merchants[merchants["risk_level"] == "Low"]["merchant_key"].to_numpy(),
        "Medium": merchants[merchants["risk_level"] == "Medium"]["merchant_key"].to_numpy(),
        "High": merchants[merchants["risk_level"] == "High"]["merchant_key"].to_numpy(),
    }
    intl_merchants = merchants[merchants["merchant_region"] == "International"]["merchant_key"].to_numpy()
    dom_merchants = merchants[merchants["merchant_region"] != "International"]["merchant_key"].to_numpy()
    merch_map = merchants.set_index("merchant_key").to_dict("index")

    records = []

    # 1. Legitimate transactions
    for _ in range(N_BASE_LEGIT):
        ck = int(rng.integers(1, N_CUSTOMERS + 1))
        cust = cust_map[ck]

        # Most legitimate txns are domestic and low/medium risk
        if rng.random() < 0.04 and len(intl_merchants) > 0:
            mk = int(rng.choice(intl_merchants))
        else:
            mk = int(rng.choice(dom_merchants))
        merch = merch_map[mk]

        is_intl = int(merch["merchant_region"] == "International")
        if is_intl:
            ch = 6
            txn_region = "International"
            dist = round(float(rng.uniform(1200, 7500)), 2)
        else:
            # 86% happen in home region
            txn_region = cust["home_region"] if rng.random() < 0.86 else merch["merchant_region"]
            ch = int(rng.choice([1, 2, 3, 4, 5], p=[0.28, 0.24, 0.06, 0.20, 0.22]))
            dist = (
                round(float(rng.exponential(18)), 2)
                if txn_region == cust["home_region"]
                else round(float(rng.uniform(180, 1100)), 2)
            )

        # Typical realistic INR-scale transaction amount (with ~2% genuine high-ticket spends)
        if rng.random() < 0.02:
            amount = round(float(rng.uniform(20_000, 48_000)), 2)
        else:
            base_amt = float(rng.lognormal(mean=7.6, sigma=0.75))
            amount = round(float(np.clip(base_amt, 120, 19_500)), 2)

        ts = _random_timestamp(rng, legit_hours)
        status = "Approved" if rng.random() < 0.96 else "Declined"

        records.append(
            {
                "customer_key": ck,
                "merchant_key": mk,
                "channel_key": ch,
                "txn_timestamp": ts,
                "amount": amount,
                "status": status,
                "txn_region": txn_region,
                "is_international": is_intl,
                "distance_from_home_km": dist,
                "is_fraud_label": 0,
            }
        )

    # Plant 15 legitimate cross-midnight pairs (to test false-positive handling)
    for _ in range(15):
        ck = int(rng.integers(1, N_CUSTOMERS + 1))
        cust = cust_map[ck]
        mk = int(rng.choice(merch_by_risk["Low"]))
        day = int(rng.integers(1, 27))
        month = int(rng.integers(1, 13))
        base_ts = datetime(2025, month, day, 23, int(rng.integers(53, 59)), int(rng.integers(0, 59)))
        second_ts = base_ts + timedelta(minutes=int(rng.integers(3, 9)))
        for t in (base_ts, second_ts):
            records.append(
                {
                    "customer_key": ck,
                    "merchant_key": mk,
                    "channel_key": 5,
                    "txn_timestamp": t,
                    "amount": round(float(rng.uniform(350, 2200)), 2),
                    "status": "Approved",
                    "txn_region": cust["home_region"],
                    "is_international": 0,
                    "distance_from_home_km": round(float(rng.uniform(1, 15)), 2),
                    "is_fraud_label": 0,
                }
            )

    # 2. Fraudulent transactions (mix of 4 realistic attack patterns + subtle hard-to-catch frauds)
    # Pattern A: Velocity bursts (including cross-midnight bursts!) - 110 txns (55 pairs)
    # Pattern B: High-amount outlier relative to limit - 85 txns
    # Pattern C: Late-night high-risk / international - 80 txns
    # Pattern D: Card-not-present distant geo anomaly - 50 txns
    # Pattern E: Subtle low-amount test frauds (realistic false negatives!) - 35 txns

    # Pattern A (55 pairs = 110 fraud txns; 15 pairs explicitly cross midnight!)
    for idx in range(55):
        ck = int(rng.integers(1, N_CUSTOMERS + 1))
        mk = int(rng.choice(merch_by_risk["High"]))
        merch = merch_map[mk]
        is_intl = int(merch["merchant_region"] == "International")
        ch = 6 if is_intl else int(rng.choice([4, 5]))
        if idx < 15:
            # Explicit midnight rollover burst: 23:54-23:58 -> 00:01-00:07 next day
            month = int(rng.integers(1, 13))
            day = int(rng.integers(1, 27))
            ts1 = datetime(2025, month, day, 23, int(rng.integers(54, 59)), int(rng.integers(0, 59)))
            ts2 = ts1 + timedelta(minutes=int(rng.integers(2, 8)))
        else:
            ts1 = _random_timestamp(rng, fraud_hours)
            ts2 = ts1 + timedelta(minutes=int(rng.integers(1, 9)))

        for t in (ts1, ts2):
            records.append(
                {
                    "customer_key": ck,
                    "merchant_key": mk,
                    "channel_key": ch,
                    "txn_timestamp": t,
                    "amount": round(float(rng.uniform(4500, 32_000)), 2),
                    "status": "Approved" if rng.random() < 0.72 else "Declined",
                    "txn_region": merch["merchant_region"],
                    "is_international": is_intl,
                    "distance_from_home_km": round(float(rng.uniform(450, 5500)), 2),
                    "is_fraud_label": 1,
                }
            )

    # Pattern B: High-amount outliers
    for _ in range(85):
        ck = int(rng.integers(1, N_CUSTOMERS + 1))
        cust = cust_map[ck]
        mk = int(rng.choice(merch_by_risk["High"]))
        merch = merch_map[mk]
        is_intl = int(merch["merchant_region"] == "International")
        amt = round(float(max(rng.uniform(22_000, 95_000), cust["credit_limit"] * rng.uniform(0.52, 0.85))), 2)
        records.append(
            {
                "customer_key": ck,
                "merchant_key": mk,
                "channel_key": 6 if is_intl else int(rng.choice([4, 5, 1])),
                "txn_timestamp": _random_timestamp(rng, fraud_hours),
                "amount": amt,
                "status": "Approved" if rng.random() < 0.68 else "Declined",
                "txn_region": merch["merchant_region"],
                "is_international": is_intl,
                "distance_from_home_km": round(float(rng.uniform(250, 4800)), 2),
                "is_fraud_label": 1,
            }
        )

    # Pattern C: Late-night high-risk / international
    for _ in range(80):
        ck = int(rng.integers(1, N_CUSTOMERS + 1))
        if rng.random() < 0.60 and len(intl_merchants) > 0:
            mk = int(rng.choice(intl_merchants))
        else:
            mk = int(rng.choice(merch_by_risk["High"]))
        merch = merch_map[mk]
        is_intl = int(merch["merchant_region"] == "International")
        month = int(rng.integers(1, 13))
        day = int(rng.integers(1, 28))
        ts = datetime(2025, month, day, int(rng.integers(0, 5)), int(rng.integers(0, 60)), int(rng.integers(0, 60)))
        records.append(
            {
                "customer_key": ck,
                "merchant_key": mk,
                "channel_key": 6 if is_intl else int(rng.choice([4, 5])),
                "txn_timestamp": ts,
                "amount": round(float(rng.uniform(5500, 29_000)), 2),
                "status": "Approved" if rng.random() < 0.74 else "Declined",
                "txn_region": merch["merchant_region"],
                "is_international": is_intl,
                "distance_from_home_km": round(float(rng.uniform(600, 6500)), 2),
                "is_fraud_label": 1,
            }
        )

    # Pattern D: Distant Card-Not-Present geo anomaly
    for _ in range(50):
        ck = int(rng.integers(1, N_CUSTOMERS + 1))
        cust = cust_map[ck]
        mk = int(rng.choice(merch_by_risk["High"]))
        merch = merch_map[mk]
        txn_region = "International" if rng.random() < 0.5 else next(r for r in REGIONS if r != cust["home_region"])
        is_intl = int(txn_region == "International")
        records.append(
            {
                "customer_key": ck,
                "merchant_key": mk,
                "channel_key": 6 if is_intl else int(rng.choice([4, 5])),
                "txn_timestamp": _random_timestamp(rng, fraud_hours),
                "amount": round(float(rng.uniform(8500, 35_000)), 2),
                "status": "Approved" if rng.random() < 0.75 else "Declined",
                "txn_region": txn_region,
                "is_international": is_intl,
                "distance_from_home_km": round(float(rng.uniform(850, 7200)), 2),
                "is_fraud_label": 1,
            }
        )

    # Pattern E: Subtle low-amount test frauds (realistic false negatives for honest reporting)
    for _ in range(35):
        ck = int(rng.integers(1, N_CUSTOMERS + 1))
        cust = cust_map[ck]
        mk = int(rng.choice(merch_by_risk["Medium"]))
        records.append(
            {
                "customer_key": ck,
                "merchant_key": mk,
                "channel_key": int(rng.choice([4, 5])),
                "txn_timestamp": _random_timestamp(rng, legit_hours),
                "amount": round(float(rng.uniform(250, 2800)), 2),
                "status": "Approved",
                "txn_region": cust["home_region"],
                "is_international": 0,
                "distance_from_home_km": round(float(rng.uniform(5, 120)), 2),
                "is_fraud_label": 1,
            }
        )

    df = pd.DataFrame(records)
    df = df.sort_values("txn_timestamp").reset_index(drop=True)
    df.insert(0, "txn_key", np.arange(1, len(df) + 1))
    df.insert(1, "transaction_id", [f"TXN{i:06d}" for i in range(1, len(df) + 1)])
    df["txn_timestamp"] = df["txn_timestamp"].dt.strftime("%Y-%m-%d %H:%M:%S")
    return df


def inject_data_quality_issues(
    customers: pd.DataFrame,
    merchants: pd.DataFrame,
    txns: pd.DataFrame,
    rng: np.random.Generator,
) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    cust_raw = customers.copy()
    merch_raw = merchants.copy()
    txn_raw = txns.copy()

    # Customers: duplicates, invalid age, missing gender, messy casing
    dup_cust = cust_raw.sample(8, random_state=SEED)
    cust_raw = pd.concat([cust_raw, dup_cust], ignore_index=True)
    cust_raw.loc[rng.choice(len(cust_raw), 6, replace=False), "age"] = np.nan
    cust_raw.loc[rng.choice(len(cust_raw), 3, replace=False), "age"] = 14
    cust_raw.loc[rng.choice(len(cust_raw), 2, replace=False), "age"] = 132
    cust_raw.loc[rng.choice(len(cust_raw), 5, replace=False), "gender"] = np.nan
    idx_g = rng.choice(len(cust_raw), 15, replace=False)
    cust_raw.loc[idx_g, "gender"] = cust_raw.loc[idx_g, "gender"].replace({"Female": " f ", "Male": "MALE"})
    idx_r = rng.choice(len(cust_raw), 20, replace=False)
    cust_raw.loc[idx_r, "home_region"] = cust_raw.loc[idx_r, "home_region"].apply(lambda s: f"  {str(s).lower()} ")

    # Merchants: missing city, messy category casing/whitespace
    merch_raw.loc[rng.choice(len(merch_raw), 4, replace=False), "merchant_city"] = np.nan
    idx_c = rng.choice(len(merch_raw), 12, replace=False)
    merch_raw.loc[idx_c, "category"] = merch_raw.loc[idx_c, "category"].apply(lambda s: f" {str(s).upper()} ")

    # Transactions: exact duplicates (120 rows)
    dup_txns = txn_raw.sample(120, random_state=SEED)
    txn_raw = pd.concat([txn_raw, dup_txns], ignore_index=True)

    # Convert timestamp to object for mixed formatting
    txn_raw["txn_timestamp"] = txn_raw["txn_timestamp"].astype(object)
    # Mixed format 1: DD-MM-YYYY HH:MM:SS (80 rows)
    idx_f1 = rng.choice(len(txn_raw), 80, replace=False)
    for i in idx_f1:
        dt = datetime.strptime(str(txn_raw.at[i, "txn_timestamp"]), "%Y-%m-%d %H:%M:%S")
        txn_raw.at[i, "txn_timestamp"] = dt.strftime("%d-%m-%Y %H:%M:%S")
    # Mixed format 2: YYYY/MM/DD HH:MM:SS (50 rows)
    remaining = np.setdiff1d(np.arange(len(txn_raw)), idx_f1)
    idx_f2 = rng.choice(remaining, 50, replace=False)
    for i in idx_f2:
        dt = datetime.strptime(str(txn_raw.at[i, "txn_timestamp"]), "%Y-%m-%d %H:%M:%S")
        txn_raw.at[i, "txn_timestamp"] = dt.strftime("%Y/%m/%d %H:%M:%S")

    # Missing values (do not overlap heavily)
    txn_raw.loc[rng.choice(len(txn_raw), 45, replace=False), "txn_region"] = np.nan
    txn_raw.loc[rng.choice(len(txn_raw), 55, replace=False), "distance_from_home_km"] = np.nan
    txn_raw.loc[rng.choice(len(txn_raw), 25, replace=False), "status"] = np.nan

    # Invalid numeric values
    bad_idx = rng.choice(len(txn_raw), 45, replace=False)
    txn_raw.loc[bad_idx[:18], "amount"] = -txn_raw.loc[bad_idx[:18], "amount"].abs()
    txn_raw.loc[bad_idx[18:28], "amount"] = 0.0
    txn_raw.loc[bad_idx[28:35], "amount"] = 9_999_999.0  # sentinel outlier error
    txn_raw.loc[bad_idx[35:], "distance_from_home_km"] = -125.5

    # Inconsistent text casing/whitespace
    idx_s = rng.choice(len(txn_raw), 90, replace=False)
    txn_raw.loc[idx_s, "status"] = txn_raw.loc[idx_s, "status"].replace(
        {"Approved": " approved ", "Declined": "DECLINED"}
    )
    idx_tr = rng.choice(len(txn_raw), 110, replace=False)
    txn_raw.loc[idx_tr, "txn_region"] = txn_raw.loc[idx_tr, "txn_region"].apply(
        lambda v: f" {str(v).lower()} " if pd.notna(v) else v
    )

    return cust_raw, merch_raw, txn_raw


def main() -> None:
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    rng = np.random.default_rng(SEED)

    channels = build_channels()
    customers = build_customers(rng)
    merchants = build_merchants(rng)
    txns = build_transactions(customers, merchants, rng)

    cust_raw, merch_raw, txn_raw = inject_data_quality_issues(customers, merchants, txns, rng)

    channels.to_csv(RAW_DIR / "channels_raw.csv", index=False)
    cust_raw.to_csv(RAW_DIR / "customers_raw.csv", index=False)
    merch_raw.to_csv(RAW_DIR / "merchants_raw.csv", index=False)
    txn_raw.to_csv(RAW_DIR / "transactions_raw.csv", index=False)

    print("Raw datasets generated successfully in:", RAW_DIR)
    print(f"  channels_raw.csv     : {len(channels):,} rows")
    print(f"  customers_raw.csv    : {len(cust_raw):,} rows (unique IDs: {cust_raw['customer_id'].nunique():,})")
    print(f"  merchants_raw.csv    : {len(merch_raw):,} rows")
    print(f"  transactions_raw.csv : {len(txn_raw):,} rows (unique IDs: {txn_raw['transaction_id'].nunique():,})")
    print(f"  Labelled fraud rows  : {int(txn_raw['is_fraud_label'].sum()):,} ({100 * txn_raw['is_fraud_label'].mean():.2f}%)")


if __name__ == "__main__":
    main()
