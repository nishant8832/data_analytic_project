"""
src/03_load_sql.py
------------------
1. Creates SQLite database (data/fraud_analytics.db) from sql/schema.sql.
2. Loads all cleaned star-schema CSVs from data/clean/.
3. Parses and runs every named query in sql/queries.sql ("-- QUERY: <name>").
4. Saves each query result as CSV inside reports/sql_results/.
"""

from __future__ import annotations

import re
import sqlite3
from pathlib import Path

import pandas as pd

ROOT_DIR = Path(__file__).resolve().parent.parent
CLEAN_DIR = ROOT_DIR / "data" / "clean"
SQL_DIR = ROOT_DIR / "sql"
DB_PATH = ROOT_DIR / "data" / "fraud_analytics.db"
SQL_OUT_DIR = ROOT_DIR / "reports" / "sql_results"


def parse_named_queries(sql_text: str) -> list[tuple[str, str]]:
    """Splits a SQL file into (query_name, sql_statement) tuples."""
    pattern = re.compile(r"--\s*QUERY:\s*(\w+)\s*\n(.*?)(?=(?:--\s*QUERY:\s*\w+)|\Z)", re.DOTALL)
    queries = []
    for name, body in pattern.findall(sql_text):
        # Strip leading/trailing whitespace and trailing semicolon for sqlite3/pandas
        stmt = body.strip().rstrip(";").strip()
        if stmt:
            queries.append((name, stmt))
    return queries


def main() -> None:
    SQL_OUT_DIR.mkdir(parents=True, exist_ok=True)
    if DB_PATH.exists():
        DB_PATH.unlink()

    schema_sql = (SQL_DIR / "schema.sql").read_text(encoding="utf-8")
    conn = sqlite3.connect(DB_PATH)
    try:
        conn.execute("PRAGMA foreign_keys = ON;")
        conn.executescript(schema_sql)

        load_order = [
            "dim_date",
            "dim_customer",
            "dim_merchant",
            "dim_channel",
            "fact_transactions",
        ]
        for table in load_order:
            df = pd.read_csv(CLEAN_DIR / f"{table}.csv")
            df.to_sql(table, conn, if_exists="append", index=False)
            cnt = conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
            print(f"Loaded {table:<20s}: {cnt:,} rows")

        conn.commit()

        queries_text = (SQL_DIR / "queries.sql").read_text(encoding="utf-8")
        named_queries = parse_named_queries(queries_text)
        print(f"\nRunning {len(named_queries)} named SQL queries:")
        for name, stmt in named_queries:
            res = pd.read_sql_query(stmt, conn)
            out_path = SQL_OUT_DIR / f"{name}.csv"
            res.to_csv(out_path, index=False)
            print(f"  {name:<35s} -> {len(res):>4} rows saved to {out_path.name}")
    finally:
        conn.close()

    print(f"\nSQLite database ready: {DB_PATH}")


if __name__ == "__main__":
    main()
