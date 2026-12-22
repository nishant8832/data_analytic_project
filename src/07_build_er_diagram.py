"""
src/07_build_er_diagram.py
--------------------------
Generates a crisp, publication-ready star-schema ER diagram PNG at
docs/ER_Diagram.png matching sql/schema.sql and sql/oracle_schema.sql.
"""

from __future__ import annotations

from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch

ROOT_DIR = Path(__file__).resolve().parent.parent
OUT_PATH = ROOT_DIR / "docs" / "ER_Diagram.png"


def draw_table(
    ax: plt.Axes,
    x: float,
    y: float,
    w: float,
    title: str,
    rows: list[tuple[str, str, str]],
    header_color: str,
    row_h: float = 0.27,
    header_h: float = 0.42,
) -> dict[str, tuple[float, float]]:
    """Draws a table box anchored at top-left (x, y) and returns anchor points."""
    total_h = header_h + len(rows) * row_h + 0.08
    # Shadow
    ax.add_patch(
        FancyBboxPatch(
            (x + 0.05, y - total_h - 0.05), w, total_h,
            boxstyle="round,pad=0.02,rounding_size=0.08",
            facecolor="#CBD5E1", edgecolor="none", alpha=0.45, zorder=1,
        )
    )
    # Body
    ax.add_patch(
        FancyBboxPatch(
            (x, y - total_h), w, total_h,
            boxstyle="round,pad=0.02,rounding_size=0.08",
            facecolor="#FFFFFF", edgecolor=header_color, linewidth=1.6, zorder=2,
        )
    )
    # Header bar
    ax.add_patch(
        FancyBboxPatch(
            (x, y - header_h), w, header_h,
            boxstyle="round,pad=0.02,rounding_size=0.08",
            facecolor=header_color, edgecolor=header_color, linewidth=1.0, zorder=3,
        )
    )
    ax.text(
        x + w / 2, y - header_h / 2, title,
        color="white", fontsize=10.5, fontweight="bold",
        ha="center", va="center", zorder=4,
    )

    for i, (badge, col, dtype) in enumerate(rows):
        cy = y - header_h - 0.04 - (i + 0.5) * row_h
        if i % 2 == 1:
            ax.add_patch(
                plt.Rectangle(
                    (x + 0.02, cy - row_h / 2), w - 0.04, row_h,
                    facecolor="#F1F5F9", edgecolor="none", zorder=2.5,
                )
            )
        badge_color = "#B91C1C" if badge == "PK" else ("#1D4ED8" if badge == "FK" else ("#0F766E" if badge == "UK" else "#64748B"))
        if badge:
            ax.text(x + 0.14, cy, badge, color=badge_color, fontsize=7.0, fontweight="bold", ha="left", va="center", zorder=4)
        ax.text(x + 0.52, cy, col, color="#0F172A", fontsize=7.6, family="monospace", ha="left", va="center", zorder=4)
        ax.text(x + w - 0.12, cy, dtype, color="#475569", fontsize=6.9, ha="right", va="center", zorder=4)

    return {
        "left": (x, y - total_h / 2),
        "right": (x + w, y - total_h / 2),
        "top": (x + w / 2, y),
        "bottom": (x + w / 2, y - total_h),
        "top_left": (x, y - header_h - 0.18),
        "top_right": (x + w, y - header_h - 0.18),
        "mid_y": y - total_h / 2,
    }


def draw_rel(
    ax: plt.Axes,
    p1: tuple[float, float],
    p2: tuple[float, float],
    label: str,
    mid_offset: tuple[float, float] = (0.0, 0.14),
    crows_dir: str = "right",
) -> None:
    """Draws an orthogonal/elbow 1-to-many connector from dimension p1 to fact p2."""
    mx = (p1[0] + p2[0]) / 2
    xs = [p1[0], mx, mx, p2[0]]
    ys = [p1[1], p1[1], p2[1], p2[1]]
    ax.plot(xs, ys, color="#334155", linewidth=1.6, zorder=1.5)

    # '1' tick near p1
    dx = 0.16 if p2[0] > p1[0] else -0.16
    ax.plot([p1[0] + dx, p1[0] + dx], [p1[1] - 0.09, p1[1] + 0.09], color="#0F172A", linewidth=1.5, zorder=3)

    # Crow's foot near p2
    cx = p2[0] - (0.18 if crows_dir == "right" else -0.18)
    ax.plot([cx, p2[0]], [p2[1], p2[1] + 0.09], color="#0F172A", linewidth=1.4, zorder=3)
    ax.plot([cx, p2[0]], [p2[1], p2[1] - 0.09], color="#0F172A", linewidth=1.4, zorder=3)
    ax.plot([cx, p2[0]], [p2[1], p2[1]], color="#0F172A", linewidth=1.4, zorder=3)

    ax.text(
        mx + mid_offset[0], (p1[1] + p2[1]) / 2 + mid_offset[1],
        f"1 : N\n{label}",
        fontsize=6.8, color="#1F4E78", fontweight="bold",
        ha="center", va="center",
        bbox=dict(boxstyle="round,pad=0.2", fc="#EFF6FF", ec="#93C5FD", lw=0.8),
        zorder=5,
    )


def main() -> None:
    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    fig, ax = plt.subplots(figsize=(14, 8.2))
    fig.patch.set_facecolor("#F8FAFC")
    ax.set_facecolor("#F8FAFC")
    ax.set_xlim(0, 14)
    ax.set_ylim(0, 8.2)
    ax.axis("off")

    # Title banner
    ax.text(
        7.0, 7.82,
        "Star Schema ER Diagram — Credit Card Transaction & Fraud Pattern Analysis",
        fontsize=15, fontweight="bold", color="#0F172A", ha="center", va="center",
    )
    ax.text(
        7.0, 7.45,
        "5 Tables  |  PK = Primary Key   FK = Foreign Key   UK = Unique Key   |   SQLite & Oracle 19c/21c Compatible",
        fontsize=9.2, color="#475569", ha="center", va="center",
    )

    dim_date = draw_table(
        ax, 0.45, 6.95, 3.35, "dim_date  (365 rows)",
        [
            ("PK", "date_key", "INT / NUMBER(8)"),
            ("UK", "full_date", "DATE"),
            ("", "year", "INT"),
            ("", "quarter", "INT (1-4)"),
            ("", "month", "INT (1-12)"),
            ("", "month_name", "VARCHAR(15)"),
            ("", "day_of_week", "VARCHAR(15)"),
            ("", "is_weekend", "INT (0/1)"),
        ],
        header_color="#2B6CB0",
    )

    dim_merch = draw_table(
        ax, 0.45, 3.65, 3.35, "dim_merchant  (80 rows)",
        [
            ("PK", "merchant_key", "INT / NUMBER(10)"),
            ("UK", "merchant_id", "VARCHAR(20)"),
            ("", "merchant_name", "VARCHAR(120)"),
            ("", "category", "VARCHAR(40)"),
            ("", "merchant_region", "VARCHAR(20)"),
            ("", "merchant_city", "VARCHAR(60)"),
            ("", "risk_level", "Low/Med/High"),
        ],
        header_color="#2B6CB0",
    )

    fact = draw_table(
        ax, 5.05, 6.45, 3.90, "fact_transactions  (11,996 rows)",
        [
            ("PK", "txn_key", "INT / NUMBER(12)"),
            ("UK", "transaction_id", "VARCHAR(20)"),
            ("FK", "date_key", "-> dim_date"),
            ("FK", "customer_key", "-> dim_customer"),
            ("FK", "merchant_key", "-> dim_merchant"),
            ("FK", "channel_key", "-> dim_channel"),
            ("", "txn_timestamp", "TIMESTAMP"),
            ("", "txn_hour", "INT (0-23)"),
            ("", "amount", "NUMBER(12,2)"),
            ("", "status", "Approved/Declined"),
            ("", "txn_region", "VARCHAR(20)"),
            ("", "is_international", "INT (0/1)"),
            ("", "distance_from_home_km", "NUMBER(10,2)"),
            ("", "is_fraud_label", "INT (0/1)"),
        ],
        header_color="#1F4E78",
        row_h=0.29,
        header_h=0.45,
    )

    dim_cust = draw_table(
        ax, 10.15, 6.95, 3.40, "dim_customer  (400 rows)",
        [
            ("PK", "customer_key", "INT / NUMBER(10)"),
            ("UK", "customer_id", "VARCHAR(20)"),
            ("", "customer_name", "VARCHAR(100)"),
            ("", "age", "INT (18-100)"),
            ("", "gender", "VARCHAR(10)"),
            ("", "home_region", "VARCHAR(20)"),
            ("", "home_city", "VARCHAR(60)"),
            ("", "card_tier", "VARCHAR(20)"),
            ("", "credit_limit", "NUMBER(12,2)"),
            ("", "account_open_date", "DATE"),
        ],
        header_color="#2B6CB0",
    )

    dim_ch = draw_table(
        ax, 10.15, 2.75, 3.40, "dim_channel  (6 rows)",
        [
            ("PK", "channel_key", "INT / NUMBER(5)"),
            ("UK", "channel_name", "VARCHAR(40)"),
            ("", "is_card_present", "INT (0/1)"),
        ],
        header_color="#2B6CB0",
    )

    # Relationships (aligned precisely to FK rows inside fact_transactions)
    draw_rel(ax, dim_date["right"], (5.05, 5.235), "date_key", mid_offset=(0.0, 0.0), crows_dir="right")
    draw_rel(ax, dim_merch["right"], (5.05, 4.655), "merchant_key", mid_offset=(0.0, 0.0), crows_dir="right")
    draw_rel(ax, dim_cust["left"], (8.95, 4.945), "customer_key", mid_offset=(0.0, 0.0), crows_dir="left")
    draw_rel(ax, dim_ch["left"], (8.95, 4.365), "channel_key", mid_offset=(0.0, 0.0), crows_dir="left")

    # Footer note (widened and positioned cleanly below all 5 tables)
    ax.add_patch(
        FancyBboxPatch(
            (0.95, 0.25), 12.1, 0.72,
            boxstyle="round,pad=0.04,rounding_size=0.08",
            facecolor="#EFF6FF", edgecolor="#93C5FD", linewidth=1.0, zorder=2,
        )
    )
    ax.text(
        7.0, 0.61,
        "Indexes on fact_transactions:  (date_key)   |   (customer_key, txn_timestamp) for LAG() velocity   |   (merchant_key)   |   (channel_key)   |   (is_fraud_label)\n"
        "Derived Analytics Layer (fact_transactions_scored.csv & Oracle view vw_fraud_flagged_transactions):  R1_High_Amount · R2_Velocity_10min · R3_LateNight_HighRisk · R4_Geo_CNP_Anomaly",
        fontsize=7.3, color="#1E3A5F", ha="center", va="center", linespacing=1.45, zorder=3,
    )

    fig.tight_layout(pad=0.3)
    fig.savefig(OUT_PATH, dpi=180, facecolor="#F8FAFC")
    plt.close(fig)
    print(f"ER Diagram PNG saved: {OUT_PATH}")


if __name__ == "__main__":
    main()
