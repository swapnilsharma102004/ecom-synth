#!/usr/bin/env python3
"""Synthetic e-commerce CSV generator."""
from __future__ import annotations

import argparse
import random
from datetime import datetime, timedelta
from pathlib import Path
import sys
from typing import Dict, List

import pandas as pd
from faker import Faker


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Generate synthetic e-commerce CSV files with deterministic structure."
    )
    parser.add_argument(
        "--output-dir",
        default="data",
        help="Directory where CSV files will be written (default: data)",
    )
    parser.add_argument(
        "--seed",
        type=int,
        default=2025,
        help="Random seed for deterministic generation (default: 2025)",
    )
    parser.add_argument(
        "--customers",
        type=int,
        default=500,
        help="Number of customers to generate (default: 500)",
    )
    parser.add_argument(
        "--products",
        type=int,
        default=200,
        help="Number of products to generate (default: 200)",
    )
    parser.add_argument(
        "--orders",
        type=int,
        default=2000,
        help="Number of orders to generate (default: 2000)",
    )
    parser.add_argument(
        "--max-items",
        type=int,
        default=5,
        help="Maximum number of order items per order (default: 5)",
    )
    parser.add_argument(
        "--reviews",
        type=int,
        default=800,
        help="Number of reviews to generate (default: 800)",
    )
    return parser.parse_args()


def init_rng(seed: int) -> Faker:
    random.seed(seed)
    faker = Faker()
    Faker.seed(seed)
    return faker


def generate_customers(faker: Faker, count: int) -> pd.DataFrame:
    rows: List[Dict[str, object]] = []
    for idx in range(1, count + 1):
        city = faker.city()
        country = faker.country()
        rows.append(
            {
                "customer_id": idx,
                "name": faker.name(),
                "email": faker.unique.email(),
                "signup_date": faker.date_time_between(start_date="-4y", end_date="now"),
                "city": city,
                "country": country,
            }
        )
    return pd.DataFrame(rows)


def generate_products(faker: Faker, count: int) -> pd.DataFrame:
    categories = [
        "Home",
        "Electronics",
        "Books",
        "Beauty",
        "Fashion",
        "Sports",
        "Grocery",
        "Toys",
        "Outdoors",
    ]
    rows: List[Dict[str, object]] = []
    for idx in range(1, count + 1):
        rows.append(
            {
                "product_id": idx,
                "title": faker.catch_phrase(),
                "category": random.choice(categories),
                "price": round(random.uniform(5, 500), 2),
                "sku": faker.unique.bothify(text="SKU-#####??"),
            }
        )
    return pd.DataFrame(rows)


def generate_orders(customers: pd.DataFrame, count: int, faker: Faker) -> pd.DataFrame:
    rows: List[Dict[str, object]] = []
    customer_ids = customers["customer_id"].tolist()
    for idx in range(1, count + 1):
        rows.append(
            {
                "order_id": idx,
                "customer_id": random.choice(customer_ids),
                "order_date": faker.date_time_between(start_date="-18m", end_date="now"),
                "total_amount": 0.0,  # placeholder, updated after items generation
            }
        )
    return pd.DataFrame(rows)


def generate_order_items(
    orders: pd.DataFrame,
    products: pd.DataFrame,
    max_items: int,
) -> pd.DataFrame:
    rows: List[Dict[str, object]] = []
    item_id = 1
    product_prices = products.set_index("product_id")["price"].to_dict()
    product_ids = products["product_id"].tolist()
    for order in orders.itertuples(index=False):
        num_items = random.randint(1, max(1, max_items))
        for _ in range(num_items):
            product_id = random.choice(product_ids)
            quantity = random.randint(1, 5)
            unit_price = product_prices[product_id]
            rows.append(
                {
                    "order_item_id": item_id,
                    "order_id": order.order_id,
                    "product_id": product_id,
                    "quantity": quantity,
                    "unit_price": unit_price,
                }
            )
            item_id += 1
    return pd.DataFrame(rows)


def generate_reviews(
    customers: pd.DataFrame,
    products: pd.DataFrame,
    orders: pd.DataFrame,
    faker: Faker,
    target_count: int,
) -> pd.DataFrame:
    rows: List[Dict[str, object]] = []
    review_id = 1
    customer_ids = customers["customer_id"].tolist()
    product_ids = products["product_id"].tolist()
    order_dates = orders.set_index("order_id")["order_date"].to_dict()

    for _ in range(target_count):
        order = random.choice(orders["order_id"].tolist())
        customer_id = random.choice(customer_ids)
        product_id = random.choice(product_ids)
        base_date = order_dates[order]
        review_date = base_date + timedelta(days=random.randint(1, 90))
        rows.append(
            {
                "review_id": review_id,
                "product_id": product_id,
                "customer_id": customer_id,
                "rating": random.randint(1, 5),
                "review_date": review_date,
                "text": faker.sentence(nb_words=15),
            }
        )
        review_id += 1
    return pd.DataFrame(rows)


def assign_totals(orders: pd.DataFrame, order_items: pd.DataFrame) -> None:
    totals = (
        order_items.assign(line_total=lambda d: d["quantity"] * d["unit_price"])
        .groupby("order_id")["line_total"]
        .sum()
    )
    orders["total_amount"] = orders["order_id"].map(totals).fillna(0).round(2)


def format_dates(df: pd.DataFrame, columns: List[str]) -> pd.DataFrame:
    for col in columns:
        if col in df.columns:
            df[col] = pd.to_datetime(df[col]).dt.strftime("%Y-%m-%dT%H:%M:%S")
    return df


def write_csv(df: pd.DataFrame, path: Path) -> None:
    df.to_csv(path, index=False)


def main() -> None:
    args = parse_args()
    try:
        faker = init_rng(args.seed)
        output_dir = Path(args.output_dir)
        output_dir.mkdir(parents=True, exist_ok=True)

        customers = generate_customers(faker, args.customers)
        products = generate_products(faker, args.products)
        orders = generate_orders(customers, args.orders, faker)
        order_items = generate_order_items(orders, products, args.max_items)
        assign_totals(orders, order_items)
        reviews = generate_reviews(customers, products, orders, faker, args.reviews)

        customers = format_dates(customers, ["signup_date"])
        orders = format_dates(orders, ["order_date"])
        reviews = format_dates(reviews, ["review_date"])

        files = {
            "customers.csv": customers,
            "products.csv": products,
            "orders.csv": orders,
            "order_items.csv": order_items,
            "reviews.csv": reviews,
        }

        for filename, dataframe in files.items():
            write_csv(dataframe, output_dir / filename)

        print(
            "Generation summary:",
            *(f"{name}: {len(df)}" for name, df in files.items()),
            sep="\n- ",
        )
        print(f"[OK] Files saved to {output_dir.resolve()}")
    except Exception as exc:  # pragma: no cover - script level guard
        print(f"[ERROR] Data generation failed: {exc}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
