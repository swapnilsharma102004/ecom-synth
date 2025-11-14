#!/usr/bin/env python3
"""Synthetic e-commerce CSV generator."""
from __future__ import annotations

import argparse
import random
from datetime import datetime, timedelta
from pathlib import Path
import sys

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
        default=42,
        help="Random seed for deterministic generation (default: 42)",
    )
    parser.add_argument(
        "--customers",
        type=int,
        default=100,
        help="Number of customers to generate (default: 100)",
    )
    parser.add_argument(
        "--products",
        type=int,
        default=40,
        help="Number of products to generate (default: 40)",
    )
    parser.add_argument(
        "--orders",
        type=int,
        default=250,
        help="Number of orders to generate (default: 250)",
    )
    parser.add_argument(
        "--max-items",
        type=int,
        default=5,
        help="Maximum number of order items per order (default: 5)",
    )
    return parser.parse_args()


def init_rng(seed: int) -> Faker:
    random.seed(seed)
    faker = Faker()
    Faker.seed(seed)
    return faker


def generate_customers(faker: Faker, count: int) -> pd.DataFrame:
    rows = []
    for idx in range(1, count + 1):
        rows.append(
            {
                "customer_id": idx,
                "first_name": faker.first_name(),
                "last_name": faker.last_name(),
                "email": faker.unique.email(),
                "phone": faker.phone_number(),
                "created_at": faker.date_time_between(start_date="-2y", end_date="now"),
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
    ]
    rows = []
    for idx in range(1, count + 1):
        rows.append(
            {
                "product_id": idx,
                "name": faker.catch_phrase(),
                "category": random.choice(categories),
                "price": round(random.uniform(5, 500), 2),
                "created_at": faker.date_time_between(start_date="-1y", end_date="now"),
            }
        )
    return pd.DataFrame(rows)


def generate_orders(customers: pd.DataFrame, count: int, faker: Faker) -> pd.DataFrame:
    rows = []
    for idx in range(1, count + 1):
        cust_id = random.choice(customers["customer_id"].tolist())
        order_date = faker.date_time_between(start_date="-18m", end_date="now")
        rows.append(
            {
                "order_id": idx,
                "customer_id": cust_id,
                "order_date": order_date,
                "status": random.choice(["processing", "shipped", "delivered", "returned"]),
                "shipping_address": faker.address().replace("\n", ", "),
            }
        )
    return pd.DataFrame(rows)


def generate_order_items(
    orders: pd.DataFrame,
    products: pd.DataFrame,
    max_items: int,
) -> pd.DataFrame:
    rows = []
    item_id = 1
    product_prices = products.set_index("product_id")["price"].to_dict()
    for order in orders.itertuples(index=False):
        num_items = random.randint(1, max(1, max_items))
        for _ in range(num_items):
            product_id = random.choice(products["product_id"].tolist())
            quantity = random.randint(1, 4)
            rows.append(
                {
                    "order_item_id": item_id,
                    "order_id": order.order_id,
                    "product_id": product_id,
                    "quantity": quantity,
                    "unit_price": product_prices[product_id],
                }
            )
            item_id += 1
    return pd.DataFrame(rows)


def generate_reviews(
    orders: pd.DataFrame,
    products: pd.DataFrame,
    faker: Faker,
) -> pd.DataFrame:
    rows = []
    review_id = 1
    for order in orders.itertuples(index=False):
        # 60% of orders have at least one review
        if random.random() > 0.6:
            continue
        product_id = random.choice(products["product_id"].tolist())
        rating = random.randint(1, 5)
        review_date = order.order_date + timedelta(days=random.randint(1, 60))
        rows.append(
            {
                "review_id": review_id,
                "order_id": order.order_id,
                "customer_id": order.customer_id,
                "product_id": product_id,
                "rating": rating,
                "comment": faker.sentence(nb_words=12),
                "review_date": review_date,
            }
        )
        review_id += 1
    return pd.DataFrame(rows)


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
        reviews = generate_reviews(orders, products, faker)

        files = {
            "customers.csv": customers,
            "products.csv": products,
            "orders.csv": orders,
            "order_items.csv": order_items,
            "reviews.csv": reviews,
        }

        for filename, dataframe in files.items():
            write_csv(dataframe, output_dir / filename)

        print(f"Generated {len(files)} files under {output_dir.resolve()}")
    except Exception as exc:  # pragma: no cover - script level guard
        print(f"[ERROR] Data generation failed: {exc}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
