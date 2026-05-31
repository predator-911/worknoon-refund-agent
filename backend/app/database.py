from __future__ import annotations

import json
import sqlite3
from contextlib import contextmanager
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Iterator

from .config import DATABASE_PATH

SCHEMA = """
CREATE TABLE IF NOT EXISTS customers (
  id INTEGER PRIMARY KEY,
  full_name TEXT NOT NULL,
  email TEXT NOT NULL UNIQUE,
  loyalty_tier TEXT NOT NULL,
  vip_status INTEGER NOT NULL DEFAULT 0 CHECK (vip_status IN (0, 1))
);
CREATE TABLE IF NOT EXISTS orders (
  order_id TEXT PRIMARY KEY,
  customer_id INTEGER NOT NULL REFERENCES customers(id),
  item_name TEXT NOT NULL,
  category TEXT NOT NULL,
  amount REAL NOT NULL CHECK (amount >= 0),
  purchase_date TEXT NOT NULL,
  delivery_date TEXT,
  delivered INTEGER NOT NULL DEFAULT 0 CHECK (delivered IN (0, 1)),
  final_sale INTEGER NOT NULL DEFAULT 0 CHECK (final_sale IN (0, 1)),
  refunded INTEGER NOT NULL DEFAULT 0 CHECK (refunded IN (0, 1)),
  CHECK ((delivered = 0 AND delivery_date IS NULL) OR (delivered = 1 AND delivery_date IS NOT NULL))
);
CREATE TABLE IF NOT EXISTS audit_logs (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  timestamp TEXT NOT NULL,
  customer TEXT,
  order_id TEXT,
  request TEXT NOT NULL,
  decision TEXT NOT NULL CHECK (decision IN ('approved', 'rejected', 'escalated')),
  tool_calls TEXT NOT NULL,
  reasoning_summary TEXT NOT NULL,
  policy_checks TEXT NOT NULL,
  confidence_score REAL NOT NULL CHECK (confidence_score >= 0 AND confidence_score <= 1),
  escalation_status INTEGER NOT NULL DEFAULT 0 CHECK (escalation_status IN (0, 1)),
  response TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_orders_customer_id ON orders(customer_id);
CREATE INDEX IF NOT EXISTS idx_audit_logs_timestamp ON audit_logs(timestamp DESC);
CREATE INDEX IF NOT EXISTS idx_audit_logs_order_id ON audit_logs(order_id);
"""

CUSTOMERS = [
    (1, "Maya Chen", "maya.chen@example.com", "Gold", 1),
    (2, "Liam Johnson", "liam.johnson@example.com", "Standard", 0),
    (3, "Sofia Martinez", "sofia.martinez@example.com", "Silver", 0),
    (4, "Noah Williams", "noah.williams@example.com", "Standard", 0),
    (5, "Ava Patel", "ava.patel@example.com", "Platinum", 1),
    (6, "Ethan Brown", "ethan.brown@example.com", "Gold", 0),
    (7, "Isabella Garcia", "isabella.garcia@example.com", "Standard", 0),
    (8, "Oliver Davis", "oliver.davis@example.com", "Silver", 0),
    (9, "Amelia Wilson", "amelia.wilson@example.com", "Gold", 1),
    (10, "Lucas Anderson", "lucas.anderson@example.com", "Standard", 0),
    (11, "Harper Thomas", "harper.thomas@example.com", "Silver", 0),
    (12, "Mateo Taylor", "mateo.taylor@example.com", "Standard", 0),
    (13, "Mia Moore", "mia.moore@example.com", "Platinum", 1),
    (14, "Elijah Jackson", "elijah.jackson@example.com", "Gold", 0),
    (15, "Evelyn White", "evelyn.white@example.com", "Standard", 0),
]

ITEMS = [
    ("Wireless Noise-Canceling Headphones", "Electronics", 249.99),
    ("Linen Summer Jacket", "Apparel", 89.00),
    ("Smart Fitness Watch", "Electronics", 179.50),
    ("Leather Weekend Bag", "Accessories", 145.00),
    ("Limited Edition Sneakers", "Footwear", 210.00),
    ("Espresso Machine", "Home", 649.00),
    ("Organic Cotton Sheet Set", "Home", 118.00),
    ("4K Computer Monitor", "Electronics", 529.00),
    ("Ceramic Cookware Set", "Home", 320.00),
    ("Cashmere Scarf", "Accessories", 75.00),
]


def _seed_orders(today: date) -> list[tuple]:
    orders = []
    for number in range(1, 31):
        item, category, amount = ITEMS[(number - 1) % len(ITEMS)]
        customer_id = ((number - 1) % 15) + 1
        age = 10 + (number % 6) * 8
        delivered = number not in {9, 19, 29}
        final_sale = number in {4, 14, 24}
        refunded = number in {3, 13, 23}
        purchase = today - timedelta(days=age + 5)
        delivery = today - timedelta(days=age) if delivered else None
        orders.append((f"ORD-{1000 + number}", customer_id, item, category, amount, purchase.isoformat(), delivery.isoformat() if delivery else None, int(delivered), int(final_sale), int(refunded)))
    return orders


def connect(path: Path | str = DATABASE_PATH) -> sqlite3.Connection:
    db_path = Path(path)
    db_path.parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(db_path, timeout=10, check_same_thread=False)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    connection.execute("PRAGMA busy_timeout = 10000")
    return connection


@contextmanager
def database(path: Path | str = DATABASE_PATH) -> Iterator[sqlite3.Connection]:
    connection = connect(path)
    try:
        yield connection
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()


def initialize_database(path: Path | str = DATABASE_PATH, reset: bool = False) -> None:
    with database(path) as connection:
        if reset:
            connection.executescript("DROP TABLE IF EXISTS audit_logs; DROP TABLE IF EXISTS orders; DROP TABLE IF EXISTS customers;")
        connection.executescript(SCHEMA)
        connection.executemany("INSERT OR IGNORE INTO customers VALUES (?, ?, ?, ?, ?)", CUSTOMERS)
        connection.executemany("INSERT OR IGNORE INTO orders VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)", _seed_orders(date.today()))


def rows(connection: sqlite3.Connection, query: str, params: tuple = ()) -> list[dict]:
    return [dict(row) for row in connection.execute(query, params).fetchall()]


def json_text(value: object) -> str:
    return json.dumps(value, separators=(",", ":"))


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()
