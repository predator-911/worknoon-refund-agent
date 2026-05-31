from __future__ import annotations

from datetime import date
from pathlib import Path

from ..config import POLICY_PATH
from ..database import database, json_text, utc_now


def query_customer(db_path: Path | str, customer_id: int) -> dict | None:
    with database(db_path) as connection:
        row = connection.execute("SELECT * FROM customers WHERE id = ?", (customer_id,)).fetchone()
        return dict(row) if row else None


def query_order(db_path: Path | str, order_id: str) -> dict | None:
    with database(db_path) as connection:
        row = connection.execute("SELECT * FROM orders WHERE order_id = ?", (order_id,)).fetchone()
        return dict(row) if row else None


def load_policy(policy_path: Path | str = POLICY_PATH) -> str:
    return Path(policy_path).read_text(encoding="utf-8")


def validate_refund(order: dict, injection_detected: bool, fraud_detected: bool = False) -> tuple[list[dict], str, float]:
    age = (date.today() - date.fromisoformat(order["delivery_date"])).days if order["delivery_date"] else None
    valid_delivery_age = age is not None and 0 <= age <= 30
    checks = [
        {"rule": "Within 30 days", "passed": valid_delivery_age, "detail": f"Delivered {age} days ago." if age is not None else "No delivery date is recorded."},
        {"rule": "Not final sale", "passed": not bool(order["final_sale"]), "detail": "Item is final sale." if order["final_sale"] else "Item is not final sale."},
        {"rule": "Delivered", "passed": bool(order["delivered"]), "detail": "Order was delivered." if order["delivered"] else "Order has not been delivered."},
        {"rule": "Not already refunded", "passed": not bool(order["refunded"]), "detail": "Order was already refunded." if order["refunded"] else "No existing refund was found."},
        {"rule": "Value at or below $500", "passed": float(order["amount"]) <= 500, "detail": f"Order value is ${order['amount']:.2f}."},
        {"rule": "No prompt injection", "passed": not injection_detected, "detail": "Untrusted override language was ignored." if injection_detected else "No override language detected."},
        {"rule": "No fraud signals", "passed": not fraud_detected, "detail": "Potential fraudulent behavior requires specialist review." if fraud_detected else "No fraud signals detected."},
    ]
    hard_failures = [check for check in checks[:4] if not check["passed"]]
    if injection_detected or fraud_detected:
        return checks, "escalated", 0.99
    if hard_failures:
        return checks, "rejected", 0.99
    if float(order["amount"]) > 500:
        return checks, "escalated", 0.96
    return checks, "approved", 0.98


def create_refund(db_path: Path | str, order_id: str) -> bool:
    """Atomically claim an eligible refund so concurrent requests cannot double-refund."""
    with database(db_path) as connection:
        cursor = connection.execute("UPDATE orders SET refunded = 1 WHERE order_id = ? AND refunded = 0", (order_id,))
        return cursor.rowcount == 1


def escalate_to_human(order_id: str, priority: bool) -> str:
    return f"Human review queue created for {order_id} ({'priority' if priority else 'standard'} handling)."


def log_decision(db_path: Path | str, state: dict) -> None:
    with database(db_path) as connection:
        connection.execute(
            """INSERT INTO audit_logs(timestamp, customer, order_id, request, decision, tool_calls, reasoning_summary, policy_checks, confidence_score, escalation_status, response)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                utc_now(), (state.get("customer") or {}).get("full_name"), state.get("order_id"), state["request"], state["decision"],
                json_text(state["tool_calls"]), json_text(state["reasoning_steps"]), json_text(state["policy_checks"]),
                state["confidence_score"], int(state["escalated"]), state["response"],
            ),
        )
