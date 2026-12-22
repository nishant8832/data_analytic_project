"""
app/streamlit_app.py
--------------------
Interactive Streamlit dashboard (Prompt P11) for Project #7:
Credit Card Transaction and Fraud Pattern Analysis.

Reads data/clean/fact_transactions_scored.csv, provides sidebar filters,
4 KPI tiles, 3 interactive Plotly charts, and a drill-down table of flagged
transactions that update dynamically with every filter.

Run locally:
    streamlit run app/streamlit_app.py
"""

from __future__ import annotations

from pathlib import Path

import pandas as pd
import plotly.express as px
import streamlit as st

ROOT_DIR = Path(__file__).resolve().parent.parent
DATA_PATH = ROOT_DIR / "data" / "clean" / "fact_transactions_scored.csv"

st.set_page_config(
    page_title="Credit Card Fraud Pattern Analysis",
    page_icon="💳",
    layout="wide",
)


@st.cache_data
def load_data() -> pd.DataFrame:
    df = pd.read_csv(DATA_PATH)
    df["month_sort"] = df["year"] * 100 + df["month"]
    return df


def main() -> None:
    if not DATA_PATH.exists():
        st.error(
            "Cleaned scored dataset not found. Run the pipeline first:\n"
            "`python src/01_generate_data.py && python src/02_clean_data.py && python src/04_analysis_charts.py`"
        )
        st.stop()

    df = load_data()

    st.title("Credit Card Transaction & Fraud Pattern Analysis")
    st.caption(
        "Data source: Synthetic INR-denominated credit card dataset (`data/clean/fact_transactions_scored.csv`, fixed seed = 42, "
        "12,000+ cleaned transactions with ~3% labelled fraud for rule-engine evaluation)."
    )

    # Sidebar filters
    st.sidebar.header("Filter Transactions")
    regions = sorted(df["txn_region"].unique().tolist())
    sel_regions = st.sidebar.multiselect("Transaction Region", regions, default=regions)

    categories = sorted(df["category"].unique().tolist())
    sel_categories = st.sidebar.multiselect("Merchant Category", categories, default=categories)

    channels = sorted(df["channel_name"].unique().tolist())
    sel_channels = st.sidebar.multiselect("Channel", channels, default=channels)

    months = (
        df[["month_sort", "month_name"]]
        .drop_duplicates()
        .sort_values("month_sort")["month_name"]
        .tolist()
    )
    sel_months = st.sidebar.multiselect("Month (2025)", months, default=months)

    rule_mode = st.sidebar.radio(
        "Flagging Threshold",
        options=["Any Rule (1+ Rules — High Recall)", "Strict (2+ Rules — High Precision)"],
        index=0,
    )
    flag_col = "flagged_any" if rule_mode.startswith("Any") else "flagged_2plus"

    filtered = df[
        df["txn_region"].isin(sel_regions)
        & df["category"].isin(sel_categories)
        & df["channel_name"].isin(sel_channels)
        & df["month_name"].isin(sel_months)
    ].copy()

    if filtered.empty:
        st.warning("No transactions match the selected filters. Please broaden your selection.")
        st.stop()

    # Compute dynamic KPIs
    total_txns = len(filtered)
    fraud_txns = int(filtered["is_fraud_label"].sum())
    fraud_rate = 100.0 * fraud_txns / total_txns if total_txns else 0.0
    flagged_txns = int(filtered[flag_col].sum())
    tp = int(((filtered[flag_col] == 1) & (filtered["is_fraud_label"] == 1)).sum())
    precision = 100.0 * tp / flagged_txns if flagged_txns else 0.0
    recall = 100.0 * tp / fraud_txns if fraud_txns else 0.0
    fraud_amt = float(filtered.loc[filtered["is_fraud_label"] == 1, "amount"].sum())

    # 4 KPI tiles
    k1, k2, k3, k4 = st.columns(4)
    k1.metric("Total Transactions", f"{total_txns:,}", f"₹{filtered['amount'].sum():,.0f} volume")
    k2.metric("Labelled Fraud Rate", f"{fraud_rate:.2f}%", f"{fraud_txns:,} fraud txns (₹{fraud_amt:,.0f})")
    k3.metric("Rule Engine Precision", f"{precision:.1f}%", f"{tp:,} / {flagged_txns:,} flagged are fraud")
    k4.metric("Rule Engine Recall", f"{recall:.1f}%", f"{tp:,} / {fraud_txns:,} frauds caught")

    st.divider()

    # 3 Interactive Charts
    c1, c2 = st.columns(2)

    with c1:
        monthly = (
            filtered.groupby(["month_sort", "month_name"], as_index=False)
            .agg(
                txn_count=("transaction_id", "count"),
                fraud_count=("is_fraud_label", "sum"),
                flagged_count=(flag_col, "sum"),
            )
            .sort_values("month_sort")
        )
        monthly["fraud_rate_pct"] = (100.0 * monthly["fraud_count"] / monthly["txn_count"]).round(2)
        fig_month = px.line(
            monthly,
            x="month_name",
            y="fraud_rate_pct",
            markers=True,
            title="Monthly Fraud Rate Trend (%)",
            labels={"month_name": "Month", "fraud_rate_pct": "Fraud Rate (%)"},
            color_discrete_sequence=["#D9534F"],
        )
        fig_month.update_layout(height=360, margin=dict(l=20, r=20, t=50, b=20))
        st.plotly_chart(fig_month, use_container_width=True)

    with c2:
        cat_reg = (
            filtered.groupby("category", as_index=False)
            .agg(
                txn_count=("transaction_id", "count"),
                fraud_count=("is_fraud_label", "sum"),
            )
        )
        cat_reg["fraud_rate_pct"] = (100.0 * cat_reg["fraud_count"] / cat_reg["txn_count"]).round(2)
        cat_reg = cat_reg.sort_values("fraud_rate_pct", ascending=True)
        fig_cat = px.bar(
            cat_reg,
            x="fraud_rate_pct",
            y="category",
            orientation="h",
            title="Fraud Rate by Merchant Category (%)",
            labels={"fraud_rate_pct": "Fraud Rate (%)", "category": "Category"},
            color="fraud_rate_pct",
            color_continuous_scale=["#2E8B57", "#E69F00", "#D9534F"],
        )
        fig_cat.update_layout(height=360, coloraxis_showscale=False, margin=dict(l=20, r=20, t=50, b=20))
        st.plotly_chart(fig_cat, use_container_width=True)

    hourly = (
        filtered.groupby("txn_hour", as_index=False)
        .agg(
            fraud_count=("is_fraud_label", "sum"),
            flagged_count=(flag_col, "sum"),
        )
        .sort_values("txn_hour")
    )
    hourly_melt = hourly.melt(
        id_vars="txn_hour",
        value_vars=["fraud_count", "flagged_count"],
        var_name="Metric",
        value_name="Transactions",
    )
    hourly_melt["Metric"] = hourly_melt["Metric"].map(
        {"fraud_count": "Labelled Fraud", "flagged_count": "Flagged by Rules"}
    )
    fig_hour = px.bar(
        hourly_melt,
        x="txn_hour",
        y="Transactions",
        color="Metric",
        barmode="group",
        title="Flagged vs. Labelled Fraud by Hour of Day (00–23)",
        labels={"txn_hour": "Hour of Day"},
        color_discrete_map={"Labelled Fraud": "#D9534F", "Flagged by Rules": "#1F4E78"},
    )
    fig_hour.update_layout(height=360, margin=dict(l=20, r=20, t=50, b=20))
    st.plotly_chart(fig_hour, use_container_width=True)

    # Drill-down table of flagged transactions
    st.subheader("Flagged Transactions Explorer (Top 100 by Risk & Amount)")
    cols_show = [
        "transaction_id", "txn_timestamp", "customer_id", "category", "channel_name",
        "txn_region", "amount", "distance_from_home_km", "mins_since_prev",
        "rules_triggered", "risk_band", "is_fraud_label",
    ]
    flagged_df = (
        filtered[filtered[flag_col] == 1][cols_show]
        .sort_values(["rules_triggered", "amount"], ascending=[False, False])
        .head(100)
    )
    st.dataframe(flagged_df, use_container_width=True, hide_index=True)

    st.caption(
        "Project #7 — Credit Card Transaction & Fraud Pattern Analysis | "
        "Note: Synthetic dataset for academic demonstration; precision/recall reflect rule-based flags (R1–R4)."
    )


if __name__ == "__main__":
    main()
