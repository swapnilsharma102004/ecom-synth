#!/usr/bin/env python3
"""Ingest generated CSVs into a normalized SQLite database."""
from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Dict

import pandas as pd
from sqlalchemy import create_engine, text


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Create SQLite database from synthetic e-commerce CSVs."
    )
    parser.add_argument(
        "--data-dir",
        default="data",
        help="Directory containing the CSV files (default: data)",
    )
    parser.add_argument(
        "--database",
        default="ecom.db",
        help="SQLite database file to create (default: ecom.db)",
    )
    parser.add_argument(
        "--echo-sql",
        action="store_true",
        help="Enable SQLAlchemy engine echo for debugging.",
    )
    return parser.parse_args()


def validate_inputs(data_dir: Path, expected_files: Dict[str, str]) -> None:
    if not data_dir.exists() or not data_dir.is_dir():
        raise FileNotFoundError(f"Data directory not found: {data_dir}")
    for name in expected_files:
        file_path = data_dir / name
        if not file_path.exists():
            raise FileNotFoundError(f"Missing required CSV file: {file_path}")


def load_all_tables(data_dir: Path) -> Dict[str, pd.DataFrame]:
    mapping = {
        "customers.csv": "customers",
        "products.csv": "products",
        "orders.csv": "orders",
        "order_items.csv": "order_items",
        "reviews.csv": "reviews",
    }
    frames: Dict[str, pd.DataFrame] = {}
    for csv_name, table_name in mapping.items():
        path = data_dir / csv_name
        date_columns = []
        if table_name in {"customers", "products"}:
            date_columns = ["created_at"]
        elif table_name == "orders":
            date_columns = ["order_date"]
        elif table_name == "reviews":
            date_columns = ["review_date"]
        frames[table_name] = pd.read_csv(
            path,
            parse_dates=date_columns if date_columns else None,
        )
    return frames


def create_tables(engine) -> None:
    schema_sql = """
    PRAGMA foreign_keys = ON;

    DROP TABLE IF EXISTS reviews;
    DROP TABLE IF EXISTS order_items;
    DROP TABLE IF EXISTS orders;
    DROP TABLE IF EXISTS products;
    DROP TABLE IF EXISTS customers;

    CREATE TABLE customers (
        customer_id INTEGER PRIMARY KEY,
        first_name TEXT NOT NULL,
        last_name TEXT NOT NULL,
        email TEXT NOT NULL UNIQUE,
        phone TEXT,
        created_at TIMESTAMP NOT NULL
    );

    CREATE TABLE products (
        product_id INTEGER PRIMARY KEY,
        name TEXT NOT NULL,
        category TEXT,
        price REAL NOT NULL,
        created_at TIMESTAMP NOT NULL
    );

    CREATE TABLE orders (
        order_id INTEGER PRIMARY KEY,
        customer_id INTEGER NOT NULL REFERENCES customers(customer_id),
        order_date TIMESTAMP NOT NULL,
        status TEXT NOT NULL,
        shipping_address TEXT
    );

    CREATE TABLE order_items (
        order_item_id INTEGER PRIMARY KEY,
        order_id INTEGER NOT NULL REFERENCES orders(order_id) ON DELETE CASCADE,
        product_id INTEGER NOT NULL REFERENCES products(product_id),
        quantity INTEGER NOT NULL,
        unit_price REAL NOT NULL
    );

    CREATE TABLE reviews (
        review_id INTEGER PRIMARY KEY,
        order_id INTEGER NOT NULL REFERENCES orders(order_id),
        customer_id INTEGER NOT NULL REFERENCES customers(customer_id),
        product_id INTEGER NOT NULL REFERENCES products(product_id),
        rating INTEGER NOT NULL CHECK (rating BETWEEN 1 AND 5),
        comment TEXT,
        review_date TIMESTAMP NOT NULL
    );
    """
    with engine.begin() as conn:
        conn.execute(text(schema_sql))


def write_tables(engine, frames: Dict[str, pd.DataFrame]) -> None:
    for table, df in frames.items():
        df.to_sql(table, engine, if_exists="append", index=False)


def print_counts(engine) -> None:
    tables = ["customers", "products", "orders", "order_items", "reviews"]
    with engine.connect() as conn:
        for table in tables:
            result = conn.execute(text(f"SELECT COUNT(*) FROM {table}"))
            count = result.scalar_one()
            print(f"{table}: {count}")


def main() -> None:
    args = parse_args()
    data_dir = Path(args.data_dir)
    database = Path(args.database)

    try:
        expected_files = {
            "customers.csv": "customers",
            "products.csv": "products",
            "orders.csv": "orders",
            "order_items.csv": "order_items",
            "reviews.csv": "reviews",
        }
        validate_inputs(data_dir, expected_files)
        frames = load_all_tables(data_dir)

        if database.exists():
            print(f"[INFO] Removing existing database at {database}")
            database.unlink()

        engine = create_engine(f"sqlite:///{database}", echo=args.echo_sql, future=True)
        create_tables(engine)
        write_tables(engine, frames)
        print_counts(engine)
        print(f"[OK] Database created at {database.resolve()}")
    except Exception as exc:
        print(f"[ERROR] Ingestion failed: {exc}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()

