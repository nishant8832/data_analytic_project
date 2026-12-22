"""
src/04_analysis_charts.py
-------------------------
Computes KPIs, applies the 4 transparent fraud detection rules (plus combined
any-rule and 2+ rules thresholds), compares flagged vs. labelled fraud
(precision, recall, F1, FPR), saves:
  - reports/kpis.json
  - data/clean/fact_transactions_scored.csv  (enriched view for Streamlit/Power BI)
  - reports/charts/01_monthly_fraud_trend.png
  - reports/charts/02_region_fraud_rate.png
  - reports/charts/03_category_fraud_risk.png
  - reports/charts/04_fraud_rules_and_hourly_pattern.png

Assumptions (also documented in README and Report):
  - Synthetic INR-denominated credit card dataset (fixed seed = 42).
  - R1 (High Amount): amount >= 20,000 OR amount >= 50% of customer credit limit.
  - R2 (Velocity Burst): <= 10 minutes since same customer's previous transaction
    (handles cross-midnight pairs accurately using full timestamp subtraction).
  - R3 (Late-Night High-Risk): hour 00-04 AND (high-risk merchant OR international)
    AND amount >= 5,000.
  - R4 (Geo CNP Anomaly): distance_from_home_km >= 800 AND card-not-present
    AND amount >= 8,000.
"""

from __future__ import annotations

import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

ROOT_DIR = Path(__file__).resolve().parent.parent
CLEAN_DIR = ROOT_DIR / "data" / "clean"
REPORTS_DIR = ROOT_DIR / "reports"
CHARTS_DIR = REPORTS_DIR / "charts"

PRIMARY = "#1F4E78"
ACCENT = "#D9534F"
SECONDARY = "#2E8B57"
MUTED = "#6C757D"
BG = "#F8FAFC"


def build_scored_dataset() -> pd.DataFrame:
    fact = pd.read_csv(CLEAN_DIR / "fact_transactions.csv")
    dim_date = pd.read_csv(CLEAN_DIR / "dim_date.csv")
    dim_cust = pd.read_csv(CLEAN_DIR / "dim_customer.csv")
    dim_merch = pd.read_csv(CLEAN_DIR / "dim_merchant.csv")
    dim_ch = pd.read_csv(CLEAN_DIR / "dim_channel.csv")

    df = (
        fact.merge(dim_date, on="date_key", how="left")
        .merge(dim_cust[["customer_key", "customer_id", "age", "gender", "home_region", "card_tier", "credit_limit"]], on="customer_key", how="left")
        .merge(dim_merch[["merchant_key", "merchant_id", "merchant_name", "category", "risk_level"]], on="merchant_key", how="left")
        .merge(dim_ch[["channel_key", "channel_name", "is_card_present"]], on="channel_key", how="left")
    )

    # Sort deterministically by customer, timestamp, transaction_id for LAG velocity rule
    df["txn_dt"] = pd.to_datetime(df["txn_timestamp"])
    df = df.sort_values(["customer_key", "txn_dt", "transaction_id"]).reset_index(drop=True)
    prev_dt = df.groupby("customer_key")["txn_dt"].shift(1)
    df["mins_since_prev"] = (df["txn_dt"] - prev_dt).dt.total_seconds() / 60.0
    df["crossed_midnight_burst"] = (
        prev_dt.notna()
        & (df["mins_since_prev"] <= 10.0)
        & (prev_dt.dt.date != df["txn_dt"].dt.date)
    ).astype(int)

    # Rule-based fraud flags
    df["r1_high_amount"] = ((df["amount"] >= 20_000) | (df["amount"] >= 0.50 * df["credit_limit"])).astype(int)
    df["r2_velocity"] = (df["mins_since_prev"].notna() & (df["mins_since_prev"] <= 10.0)).astype(int)
    df["r3_night_high_risk"] = (
        df["txn_hour"].between(0, 4)
        & ((df["risk_level"] == "High") | (df["is_international"] == 1))
        & (df["amount"] >= 5_000)
    ).astype(int)
    df["r4_geo_cnp"] = (
        (df["distance_from_home_km"] >= 800)
        & (df["is_card_present"] == 0)
        & (df["amount"] >= 8_000)
    ).astype(int)

    df["rules_triggered"] = (
        df["r1_high_amount"]
        + df["r2_velocity"]
        + df["r3_night_high_risk"]
        + df["r4_geo_cnp"]
    )
    df["flagged_any"] = (df["rules_triggered"] >= 1).astype(int)
    df["flagged_2plus"] = (df["rules_triggered"] >= 2).astype(int)
    df["risk_band"] = np.select(
        [df["rules_triggered"] >= 2, df["rules_triggered"] == 1],
        ["High Risk (2+ Rules)", "Medium Risk (1 Rule)"],
        default="Low Risk (0 Rules)",
    )

    df = df.sort_values("txn_key").reset_index(drop=True)
    return df


def eval_binary(y_true: pd.Series, y_pred: pd.Series) -> dict[str, float | int]:
    tp = int(((y_true == 1) & (y_pred == 1)).sum())
    fp = int(((y_true == 0) & (y_pred == 1)).sum())
    fn = int(((y_true == 1) & (y_pred == 0)).sum())
    tn = int(((y_true == 0) & (y_pred == 0)).sum())
    precision = round(100.0 * tp / (tp + fp), 2) if (tp + fp) else 0.0
    recall = round(100.0 * tp / (tp + fn), 2) if (tp + fn) else 0.0
    f1 = round(2 * precision * recall / (precision + recall), 2) if (precision + recall) else 0.0
    fpr = round(100.0 * fp / (fp + tn), 2) if (fp + tn) else 0.0
    return {
        "tp": tp, "fp": fp, "fn": fn, "tn": tn,
        "flagged": tp + fp,
        "precision_pct": precision,
        "recall_pct": recall,
        "f1_pct": f1,
        "false_positive_rate_pct": fpr,
    }


def make_charts(df: pd.DataFrame, rule_metrics: dict[str, dict]) -> None:
    CHARTS_DIR.mkdir(parents=True, exist_ok=True)
    plt.rcParams.update({
        "figure.facecolor": "white",
        "axes.facecolor": BG,
        "axes.edgecolor": "#CBD5E1",
        "axes.grid": True,
        "grid.alpha": 0.45,
        "grid.linestyle": "--",
        "font.size": 10,
    })

    # Chart 1: Monthly transaction volume vs fraud rate
    monthly = (
        df.groupby(["month", "month_name"], as_index=False)
        .agg(
            txn_count=("transaction_id", "count"),
            fraud_count=("is_fraud_label", "sum"),
            fraud_amount=("amount", lambda s: s[df.loc[s.index, "is_fraud_label"] == 1].sum()),
        )
        .sort_values("month")
    )
    monthly["fraud_rate_pct"] = 100.0 * monthly["fraud_count"] / monthly["txn_count"]

    fig, ax1 = plt.subplots(figsize=(10, 5.2))
    bars = ax1.bar(monthly["month_name"], monthly["txn_count"], color=PRIMARY, alpha=0.85, label="Total Transactions")
    ax1.set_title("Monthly Transaction Volume vs. Fraud Rate (2025)", fontsize=13, fontweight="bold", pad=28)
    ax1.set_xlabel("Month")
    ax1.set_ylabel("Total Transactions", color=PRIMARY)
    ax1.set_ylim(0, monthly["txn_count"].max() * 1.18)
    ax1.tick_params(axis="y", labelcolor=PRIMARY)

    ax2 = ax1.twinx()
    ax2.plot(monthly["month_name"], monthly["fraud_rate_pct"], color=ACCENT, marker="o", linewidth=2.4, label="Fraud Rate (%)")
    ax2.set_ylabel("Fraud Rate (%)", color=ACCENT)
    ax2.set_ylim(1.5, monthly["fraud_rate_pct"].max() * 1.18)
    ax2.tick_params(axis="y", labelcolor=ACCENT)
    ax2.grid(False)
    for x, y in zip(monthly["month_name"], monthly["fraud_rate_pct"]):
        ax2.annotate(
            f"{y:.1f}%", (x, y),
            textcoords="offset points", xytext=(0, 8), ha="center",
            fontsize=8, fontweight="bold", color=ACCENT,
            bbox=dict(boxstyle="round,pad=0.18", fc="white", ec="none", alpha=0.82),
        )

    lines1, labels1 = ax1.get_legend_handles_labels()
    lines2, labels2 = ax2.get_legend_handles_labels()
    ax1.legend(
        lines1 + lines2, labels1 + labels2,
        loc="upper center", bbox_to_anchor=(0.5, 1.09), ncol=2, frameon=False,
    )
    fig.tight_layout()
    fig.savefig(CHARTS_DIR / "01_monthly_fraud_trend.png", dpi=150)
    plt.close(fig)

    # Chart 2: Fraud rate by transaction region
    reg = (
        df.groupby("txn_region", as_index=False)
        .agg(
            txn_count=("transaction_id", "count"),
            fraud_count=("is_fraud_label", "sum"),
            fraud_amount=("amount", lambda s: s[df.loc[s.index, "is_fraud_label"] == 1].sum()),
        )
    )
    reg["fraud_rate_pct"] = 100.0 * reg["fraud_count"] / reg["txn_count"]
    reg = reg.sort_values("fraud_rate_pct", ascending=True)

    fig, ax = plt.subplots(figsize=(9, 4.8))
    colors = [ACCENT if r == "International" else PRIMARY for r in reg["txn_region"]]
    hbars = ax.barh(reg["txn_region"], reg["fraud_rate_pct"], color=colors, alpha=0.9)
    ax.set_title("Fraud Rate by Transaction Region (%)", fontsize=13, fontweight="bold", pad=12)
    ax.set_xlabel("Fraud Rate (%)")
    ax.set_ylabel("Transaction Region")
    for bar, (_, row) in zip(hbars, reg.iterrows()):
        ax.text(bar.get_width() + 0.15, bar.get_y() + bar.get_height() / 2,
                f"{row['fraud_rate_pct']:.2f}% ({int(row['fraud_count'])} txns)", va="center", fontsize=9)
    ax.set_xlim(0, reg["fraud_rate_pct"].max() * 1.32)
    fig.tight_layout()
    fig.savefig(CHARTS_DIR / "02_region_fraud_rate.png", dpi=150)
    plt.close(fig)

    # Chart 3: Fraud rate & count by merchant category
    cat = (
        df.groupby(["category", "risk_level"], as_index=False)
        .agg(
            txn_count=("transaction_id", "count"),
            fraud_count=("is_fraud_label", "sum"),
        )
    )
    cat["fraud_rate_pct"] = 100.0 * cat["fraud_count"] / cat["txn_count"]
    cat = cat.sort_values("fraud_rate_pct", ascending=True)

    risk_palette = {"Low": SECONDARY, "Medium": "#E69F00", "High": ACCENT}
    fig, ax = plt.subplots(figsize=(10, 5.5))
    cbars = ax.barh(cat["category"], cat["fraud_rate_pct"], color=[risk_palette[r] for r in cat["risk_level"]])
    ax.set_title("Fraud Rate by Merchant Category (Coloured by Risk Level)", fontsize=13, fontweight="bold", pad=12)
    ax.set_xlabel("Fraud Rate (%)")
    ax.set_ylabel("Merchant Category")
    for bar, (_, row) in zip(cbars, cat.iterrows()):
        ax.text(bar.get_width() + 0.12, bar.get_y() + bar.get_height() / 2,
                f"{row['fraud_rate_pct']:.2f}% ({int(row['fraud_count'])})", va="center", fontsize=8.5)
    from matplotlib.patches import Patch
    legend_handles = [Patch(color=risk_palette[k], label=f"{k} Risk") for k in ("High", "Medium", "Low")]
    ax.legend(handles=legend_handles, loc="lower right", frameon=True)
    ax.set_xlim(0, cat["fraud_rate_pct"].max() * 1.30)
    fig.tight_layout()
    fig.savefig(CHARTS_DIR / "03_category_fraud_risk.png", dpi=150)
    plt.close(fig)

    # Chart 4: Problem Area — Hourly fraud concentration + Rule Precision vs Recall
    hourly = (
        df.groupby("txn_hour", as_index=False)
        .agg(
            txn_count=("transaction_id", "count"),
            fraud_count=("is_fraud_label", "sum"),
            flagged_count=("flagged_any", "sum"),
        )
        .sort_values("txn_hour")
    )
    hourly["fraud_rate_pct"] = 100.0 * hourly["fraud_count"] / hourly["txn_count"]

    fig, (ax_l, ax_r) = plt.subplots(1, 2, figsize=(13, 5))
    ax_l.bar(hourly["txn_hour"], hourly["fraud_rate_pct"],
             color=[ACCENT if h <= 4 else PRIMARY for h in hourly["txn_hour"]], alpha=0.88)
    ax_l.axvspan(-0.5, 4.5, color=ACCENT, alpha=0.10, label="Late-Night Risk Window (00-04)")
    ax_l.set_title("Fraud Rate by Hour of Day (00-23)", fontsize=12, fontweight="bold")
    ax_l.set_xlabel("Hour of Day")
    ax_l.set_ylabel("Fraud Rate (%)")
    ax_l.set_xticks(range(0, 24, 2))
    ax_l.legend(loc="upper right", fontsize=8.5)

    names = list(rule_metrics.keys())
    short_labels = ["R1:\nHigh Amt", "R2:\nVelocity", "R3:\nNight Risk", "R4:\nGeo CNP", "Combined\n(Any)", "Combined\n(2+ Rules)"]
    prec = [rule_metrics[k]["precision_pct"] for k in names]
    rec = [rule_metrics[k]["recall_pct"] for k in names]
    x = np.arange(len(names))
    w = 0.36
    b1 = ax_r.bar(x - w / 2, prec, width=w, color=PRIMARY, label="Precision (%)")
    b2 = ax_r.bar(x + w / 2, rec, width=w, color=ACCENT, label="Recall (%)")
    ax_r.set_title("Rule Engine: Precision vs. Recall", fontsize=12, fontweight="bold")
    ax_r.set_xticks(x)
    ax_r.set_xticklabels(short_labels, fontsize=8.5)
    ax_r.set_ylabel("Percentage (%)")
    ax_r.set_ylim(0, 114)
    ax_r.legend(loc="upper left", fontsize=8.5, frameon=True)
    for b in list(b1) + list(b2):
        ax_r.text(b.get_x() + b.get_width() / 2, b.get_height() + 1.5, f"{b.get_height():.0f}%",
                  ha="center", va="bottom", fontsize=7.5)

    fig.suptitle("Problem Area Deep Dive: Late-Night Patterns & Rule Detection Accuracy", fontsize=13, fontweight="bold", y=1.02)
    fig.tight_layout()
    fig.savefig(CHARTS_DIR / "04_fraud_rules_and_hourly_pattern.png", dpi=150, bbox_inches="tight")
    plt.close(fig)


def main() -> None:
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    df = build_scored_dataset()

    # Save enriched dataset for Streamlit & Power BI
    export_df = df.drop(columns=["txn_dt"])
    export_df.to_csv(CLEAN_DIR / "fact_transactions_scored.csv", index=False)

    y = df["is_fraud_label"]
    rule_metrics = {
        "R1_High_Amount": eval_binary(y, df["r1_high_amount"]),
        "R2_Velocity_10min": eval_binary(y, df["r2_velocity"]),
        "R3_LateNight_HighRisk": eval_binary(y, df["r3_night_high_risk"]),
        "R4_Geo_CNP_Anomaly": eval_binary(y, df["r4_geo_cnp"]),
        "Combined_Any_Rule": eval_binary(y, df["flagged_any"]),
        "Combined_2Plus_Rules": eval_binary(y, df["flagged_2plus"]),
    }

    fraud_df = df[df["is_fraud_label"] == 1]
    reg_summary = (
        df.groupby("txn_region")
        .agg(txn_count=("transaction_id", "count"), fraud_count=("is_fraud_label", "sum"))
        .assign(fraud_rate_pct=lambda x: (100.0 * x["fraud_count"] / x["txn_count"]).round(2))
        .sort_values("fraud_rate_pct", ascending=False)
    )
    cat_summary = (
        df.groupby("category")
        .agg(txn_count=("transaction_id", "count"), fraud_count=("is_fraud_label", "sum"))
        .assign(fraud_rate_pct=lambda x: (100.0 * x["fraud_count"] / x["txn_count"]).round(2))
        .sort_values("fraud_rate_pct", ascending=False)
    )

    kpis = {
        "total_transactions": int(len(df)),
        "total_amount": round(float(df["amount"].sum()), 2),
        "avg_amount": round(float(df["amount"].mean()), 2),
        "labelled_fraud_count": int(y.sum()),
        "fraud_rate_pct": round(100.0 * float(y.mean()), 2),
        "fraud_amount": round(float(fraud_df["amount"].sum()), 2),
        "fraud_value_share_pct": round(100.0 * float(fraud_df["amount"].sum()) / float(df["amount"].sum()), 2),
        "avg_fraud_ticket": round(float(fraud_df["amount"].mean()), 2),
        "midnight_velocity_bursts_detected": int(df["crossed_midnight_burst"].sum()),
        "midnight_velocity_true_fraud": int(df.loc[df["crossed_midnight_burst"] == 1, "is_fraud_label"].sum()),
        "late_night_fraud_share_pct": round(100.0 * float(fraud_df["txn_hour"].between(0, 4).mean()), 2),
        "top_risk_region": str(reg_summary.index[0]),
        "top_risk_region_fraud_rate_pct": float(reg_summary.iloc[0]["fraud_rate_pct"]),
        "top_risk_category": str(cat_summary.index[0]),
        "top_risk_category_fraud_rate_pct": float(cat_summary.iloc[0]["fraud_rate_pct"]),
        "rule_metrics": rule_metrics,
    }

    (REPORTS_DIR / "kpis.json").write_text(json.dumps(kpis, indent=2), encoding="utf-8")
    make_charts(df, rule_metrics)

    print("Analysis complete! Saved reports/kpis.json and 4 PNG charts in reports/charts/")
    print(f"  Total txns          : {kpis['total_transactions']:,}")
    print(f"  Total amount        : {kpis['total_amount']:,.2f}")
    print(f"  Labelled fraud      : {kpis['labelled_fraud_count']:,} ({kpis['fraud_rate_pct']:.2f}%)")
    print(f"  Fraud amount        : {kpis['fraud_amount']:,.2f} ({kpis['fraud_value_share_pct']:.2f}% of value)")
    print(f"  Midnight bursts     : {kpis['midnight_velocity_bursts_detected']} ({kpis['midnight_velocity_true_fraud']} true fraud)")
    print("\nRule Engine Summary:")
    for rname, m in rule_metrics.items():
        print(f"  {rname:<22s} | Flagged={m['flagged']:>4} | TP={m['tp']:>3} FP={m['fp']:>3} FN={m['fn']:>3} | "
              f"P={m['precision_pct']:>5.1f}% R={m['recall_pct']:>5.1f}% F1={m['f1_pct']:>5.1f}%")


if __name__ == "__main__":
    main()
