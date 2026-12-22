# Star Schema & ER Diagram Guide (for draw.io)

This document describes the star schema for **Project #7: Credit Card Transaction and Fraud Pattern Analysis** so you can recreate the exact ER diagram in [draw.io](https://app.diagrams.net/) in 2 minutes.

---

## Visual Diagram (Mermaid)

```mermaid
erDiagram
    dim_date ||--o{ fact_transactions : "date_key"
    dim_customer ||--o{ fact_transactions : "customer_key"
    dim_merchant ||--o{ fact_transactions : "merchant_key"
    dim_channel ||--o{ fact_transactions : "channel_key"

    dim_date {
        int date_key PK
        date full_date UK
        int year
        int quarter
        int month
        varchar month_name
        varchar day_of_week
        int is_weekend
    }

    dim_customer {
        int customer_key PK
        varchar customer_id UK
        varchar customer_name
        int age
        varchar gender
        varchar home_region
        varchar home_city
        varchar card_tier
        decimal credit_limit
        date account_open_date
    }

    dim_merchant {
        int merchant_key PK
        varchar merchant_id UK
        varchar merchant_name
        varchar category
        varchar merchant_region
        varchar merchant_city
        varchar risk_level
    }

    dim_channel {
        int channel_key PK
        varchar channel_name UK
        int is_card_present
    }

    fact_transactions {
        int txn_key PK
        varchar transaction_id UK
        int date_key FK
        int customer_key FK
        int merchant_key FK
        int channel_key FK
        timestamp txn_timestamp
        int txn_hour
        decimal amount
        varchar status
        varchar txn_region
        int is_international
        decimal distance_from_home_km
        int is_fraud_label
    }
```

## How to Draw in draw.io (Step-by-Step)
1. Open [app.diagrams.net](https://app.diagrams.net/) → **Create New Diagram** → **Blank Diagram**.
2. Enable **Entity Relation** shapes in the left sidebar (`+ More Shapes...` → check `Entity Relation`).
3. Place **`fact_transactions`** in the center with a light blue header (`#1F4E78`, white bold text).
4. Place **`dim_date`** (top-left), **`dim_customer`** (top-right), **`dim_merchant`** (bottom-left), and **`dim_channel`** (bottom-right) around it with soft slate headers (`#3B6E9C`).
5. Draw **1-to-many (`1 —<`)** relationship lines from each dimension's Primary Key (`PK`) to the matching Foreign Key (`FK`) in `fact_transactions`.
6. Label each connector with its join key (`date_key`, `customer_key`, `merchant_key`, `channel_key`).
7. Export as **`docs/ER_Diagram.png`** and embed it in your final report or slides!

## Oracle vs. SQLite Data-Type Mapping
| Column Type | SQLite (`sql/schema.sql`) | Oracle SQL (`sql/oracle_schema.sql`) |
|---|---|---|
| Keys / Integers | `INTEGER` | `NUMBER(p)` |
| Currency / Distance | `REAL` | `NUMBER(12, 2)` / `NUMBER(10, 2)` |
| Text Labels | `TEXT` | `VARCHAR2(n)` |
| Timestamps | `TEXT` (`YYYY-MM-DD HH:MM:SS`) | `TIMESTAMP` |
| Date Subtraction | `(julianday(a) - julianday(b)) * 1440` | `(CAST(a AS DATE) - CAST(b AS DATE)) * 1440` |
