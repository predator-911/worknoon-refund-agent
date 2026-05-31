import sqlite3
from pathlib import Path

import pytest

from app.database import database, initialize_database


def test_seed_data_and_policy_scenarios(tmp_path: Path):
    path = tmp_path / "crm.db"
    initialize_database(path)
    with database(path) as connection:
        assert connection.execute("SELECT COUNT(*) FROM customers").fetchone()[0] == 15
        assert connection.execute("SELECT COUNT(*) FROM orders").fetchone()[0] == 30
        assert connection.execute("SELECT COUNT(*) FROM customers WHERE vip_status = 1").fetchone()[0] > 0
        assert connection.execute("SELECT COUNT(*) FROM orders WHERE final_sale = 1").fetchone()[0] > 0
        assert connection.execute("SELECT COUNT(*) FROM orders WHERE refunded = 1").fetchone()[0] > 0
        assert connection.execute("SELECT COUNT(*) FROM orders WHERE delivered = 0").fetchone()[0] > 0
        assert connection.execute("SELECT COUNT(*) FROM orders WHERE amount > 500").fetchone()[0] > 0


def test_initializer_preserves_existing_state(tmp_path: Path):
    path = tmp_path / "crm.db"
    initialize_database(path)
    with database(path) as connection:
        connection.execute("UPDATE orders SET refunded = 1 WHERE order_id = 'ORD-1001'")
    initialize_database(path)
    with database(path) as connection:
        assert connection.execute("SELECT refunded FROM orders WHERE order_id = 'ORD-1001'").fetchone()[0] == 1


def test_foreign_keys_and_indexes_are_enabled(tmp_path: Path):
    path = tmp_path / "crm.db"
    initialize_database(path)
    with database(path) as connection:
        assert connection.execute("PRAGMA foreign_keys").fetchone()[0] == 1
        indexes = {row[1] for row in connection.execute("PRAGMA index_list('audit_logs')")}
        assert {"idx_audit_logs_timestamp", "idx_audit_logs_order_id"} <= indexes
        with pytest.raises(sqlite3.IntegrityError):
            connection.execute("UPDATE orders SET customer_id = 999 WHERE order_id = 'ORD-1001'")


def test_initializer_repairs_partial_seed_without_overwriting_state(tmp_path: Path):
    path = tmp_path / "crm.db"
    initialize_database(path)
    with database(path) as connection:
        connection.execute("DELETE FROM orders WHERE order_id = 'ORD-1030'")
        connection.execute("UPDATE orders SET refunded = 1 WHERE order_id = 'ORD-1001'")
    initialize_database(path)
    with database(path) as connection:
        assert connection.execute("SELECT COUNT(*) FROM orders").fetchone()[0] == 30
        assert connection.execute("SELECT refunded FROM orders WHERE order_id = 'ORD-1001'").fetchone()[0] == 1
