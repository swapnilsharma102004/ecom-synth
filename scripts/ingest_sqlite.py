#!/usr/bin/env python3
"""Ingest CSVs into SQLite with validation, deduplication, and FK constraints."""
from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Dict, List, Tuple

import pandas as pd
from sqlalchemy import create_engine, text
from sqlalchemy.exc import IntegrityError, OperationalError

SCHEMA: Dict[str, Dict[str, object]] = {
    "customers": {
        "csv": "customers.csv",
        "columns": [
            ("customer_id", "INTEGER"),
            ("name", "TEXT"),
            ("email", "TEXT"),
            ("signup_date", "TEXT"),
            ("city", "TEXT"),
            ("country", "TEXT"),
        ],
        "unique": ["email"],
    },
    "products": {
        "csv": "products.csv",
        "columns": [
            ("product_id", "INTEGER"),
            ("title", "TEXT"),
            ("category", "TEXT"),
            ("price", "REAL"),
            ("sku", "TEXT"),
        ],
        "unique": ["sku"],
    },
    "orders": {
        "csv": "orders.csv",
        "columns": [
            ("order_id", "INTEGER"),
            ("customer_id", "INTEGER"),
            ("order_date", "TEXT"),
            ("total_amount", "REAL"),
        ],
        "unique": None,
    },
    "order_items": {
        "csv": "order_items.csv",
        "columns": [
            ("order_item_id", "INTEGER"),
            ("order_id", "INTEGER"),
            ("product_id", "INTEGER"),
            ("quantity", "INTEGER"),
            ("unit_price", "REAL"),
        ],
        "unique": None,
    },
    "reviews": {
        "csv": "reviews.csv",
        "columns": [
            ("review_id", "INTEGER"),
            ("product_id", "INTEGER"),
            ("customer_id", "INTEGER"),
            ("rating", "INTEGER"),
            ("review_date", "TEXT"),
            ("text", "TEXT"),
        ],
        "unique": None,
    },
}


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Load synthetic CSVs into SQLite.")
    parser.add_argument("--data-dir", default="data", help="Directory containing CSV files.")
    parser.add_argument(
        "--database",
        default="db/ecom.db",
        help="SQLite database path (directories created if missing).",
    )
    parser.add_argument("--echo-sql", action="store_true", help="Enable SQLAlchemy engine echo.")
    return parser.parse_args()


def validate_inputs(data_dir: Path) -> None:
    if not data_dir.exists() or not data_dir.is_dir():
        raise FileNotFoundError(f"Data directory not found: {data_dir}")
    for meta in SCHEMA.values():
        csv_path = data_dir / meta["csv"]
        if not csv_path.exists():
            raise FileNotFoundError(f"Missing required CSV file: {csv_path}")


def cast_column(series: pd.Series, dtype: str) -> pd.Series:
    if dtype == "INTEGER":
        return pd.to_numeric(series, errors="raise").astype("int64")
    if dtype == "REAL":
        return pd.to_numeric(series, errors="raise").astype("float64")
    return series.astype(str)


def validate_and_prepare(df: pd.DataFrame, columns: List[Tuple[str, str]]) -> pd.DataFrame:
    missing = [name for name, _ in columns if name not in df.columns]
    if missing:
        raise ValueError(f"Missing columns: {missing}")
    ordered = df[[name for name, _ in columns]].copy()
    for col, dtype in columns:
        ordered[col] = cast_column(ordered[col], dtype)
    return ordered


def drop_duplicates(df: pd.DataFrame, subset: List[str], table: str) -> pd.DataFrame:
    if not subset:
        return df
    before = len(df)
    deduped = df.drop_duplicates(subset=subset, keep="first")
    dropped = before - len(deduped)
    if dropped:
        print(f"[WARN] Dropped {dropped} duplicate rows from {table} on keys {subset}")
    return deduped


def load_dataframes(data_dir: Path) -> Dict[str, pd.DataFrame]:
    frames: Dict[str, pd.DataFrame] = {}
    for table, meta in SCHEMA.items():
        csv_path = data_dir / meta["csv"]
        df = pd.read_csv(csv_path)
        df = validate_and_prepare(df, meta["columns"])
        df = drop_duplicates(df, meta.get("unique") or [], table)
        frames[table] = df
    return frames


def ensure_database_path(database: Path) -> None:
    database.parent.mkdir(parents=True, exist_ok=True)


def create_tables(engine) -> None:
    statements = [
        "PRAGMA foreign_keys = ON",
        "DROP TABLE IF EXISTS reviews",
        "DROP TABLE IF EXISTS order_items",
        "DROP TABLE IF EXISTS orders",
        "DROP TABLE IF EXISTS products",
        "DROP TABLE IF EXISTS customers",
        """
        CREATE TABLE customers (
            customer_id INTEGER PRIMARY KEY,
            name TEXT,
            email TEXT UNIQUE,
            signup_date TEXT,
            city TEXT,
            country TEXT
        )
        """,
        """
        CREATE TABLE products (
            product_id INTEGER PRIMARY KEY,
            title TEXT,
            category TEXT,
            price REAL,
            sku TEXT UNIQUE
        )
        """,
        """
        CREATE TABLE orders (
            order_id INTEGER PRIMARY KEY,
            customer_id INTEGER,
            order_date TEXT,
            total_amount REAL,
            FOREIGN KEY(customer_id) REFERENCES customers(customer_id)
        )
        """,
        """
        CREATE TABLE order_items (
            order_item_id INTEGER PRIMARY KEY,
            order_id INTEGER,
            product_id INTEGER,
            quantity INTEGER,
            unit_price REAL,
            FOREIGN KEY(order_id) REFERENCES orders(order_id),
            FOREIGN KEY(product_id) REFERENCES products(product_id)
        )
        """,
        """
        CREATE TABLE reviews (
            review_id INTEGER PRIMARY KEY,
            product_id INTEGER,
            customer_id INTEGER,
            rating INTEGER,
            review_date TEXT,
            text TEXT,
            FOREIGN KEY(product_id) REFERENCES products(product_id),
            FOREIGN KEY(customer_id) REFERENCES customers(customer_id)
        )
        """,
    ]
    with engine.begin() as conn:
        for stmt in statements:
            conn.execute(text(stmt))


def insert_table(engine, table: str, df: pd.DataFrame) -> None:
    if df.empty:
        print(f"[INFO] Skipping {table}: no rows after validation.")
        return
    try:
        with engine.begin() as conn:
            df.to_sql(table, conn, if_exists="append", index=False)
        with engine.connect() as conn:
            count = conn.execute(text(f"SELECT COUNT(*) FROM {table}")).scalar_one()
        print(f"[OK] Inserted {len(df)} rows into {table} (total: {count})")
    except IntegrityError as exc:
        raise RuntimeError(
            f"Integrity error while inserting into {table}: {exc.orig}"
        ) from exc


def main() -> None:
    args = parse_args()
    data_dir = Path(args.data_dir)
    database = Path(args.database)

    try:
        validate_inputs(data_dir)
        frames = load_dataframes(data_dir)

        ensure_database_path(database)
        if database.exists():
            print(f"[INFO] Removing existing database at {database}")
            database.unlink()

        engine = create_engine(f"sqlite:///{database}", echo=args.echo_sql, future=True)
        create_tables(engine)

        order = ["customers", "products", "orders", "order_items", "reviews"]
        for table in order:
            insert_table(engine, table, frames[table])

        print(f"[SUCCESS] Database ready at {database.resolve()}")
    except FileNotFoundError as exc:
        print(f"[ERROR] {exc}. Ensure CSVs exist in the data directory.", file=sys.stderr)
        sys.exit(1)
    except ValueError as exc:
        print(f"[ERROR] Validation failed: {exc}. Check CSV formatting.", file=sys.stderr)
        sys.exit(1)
    except RuntimeError as exc:
        print(
            f"[ERROR] {exc}. Resolve data integrity issues (duplicates or FK mismatches) and retry.",
            file=sys.stderr,
        )
        sys.exit(1)
    except OperationalError as exc:
        print(
            f"[ERROR] Database operation failed: {exc}. Close other connections/locks and retry.",
            file=sys.stderr,
        )
        sys.exit(1)
    except Exception as exc:
        print(
            f"[ERROR] Unexpected failure: {exc}. Re-run with --echo-sql for details.",
            file=sys.stderr,
        )
        sys.exit(1)


if __name__ == "__main__":
    main()

