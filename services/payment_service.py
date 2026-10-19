"""Payment records.

The project stores payments as database rows only - no real payment gateway
is involved. Design assumption (Review 1): one payment settles one order
(PAYMENT.Order_ID is UNIQUE), so a failed payment is *retried by updating its
status*, not by adding a second row.

Status rules
    Pending   -> Completed | Failed
    Failed    -> Pending | Completed
    Completed -> Refunded
    Refunded  -> (final)
A payment must equal the order total. Completing a payment moves a 'Placed'
order to 'Processing'.
"""
from __future__ import annotations

from datetime import date
from decimal import Decimal
from typing import Any

from database.connection import query, query_one, scalar, transaction
from database.errors import (BusinessRuleError, IntegrityViolation, NotFoundError,
                             ValidationError)
from services.base import _like_term
from services.entities import PAYMENT_METHODS, PAYMENT_STATUSES
from services.validators import clean_choice, clean_date, clean_decimal, clean_int

ALLOWED_TRANSITIONS = {
    "Pending": {"Completed", "Failed"},
    "Failed": {"Pending", "Completed"},
    "Completed": {"Refunded"},
    "Refunded": set(),
}
SORT_COLUMNS = ("Payment_ID", "Order_ID", "Customer", "Payment_Date", "Amount", "Method", "Status")


def _clean(method, status, pay_date, amount) -> tuple[str, str, date, Decimal]:
    problems = []
    out: list[Any] = []
    for label, fn, value in (
        ("Payment method", lambda v: clean_choice(v, PAYMENT_METHODS), method),
        ("Payment status", lambda v: clean_choice(v, PAYMENT_STATUSES), status),
        ("Payment date", clean_date, pay_date),
        ("Amount", lambda v: clean_decimal(v, positive=True), amount),
    ):
        try:
            out.append(fn(value))
        except ValueError as exc:
            problems.append(f"{label} {exc}.")
    if problems:
        raise ValidationError(problems)
    return tuple(out)  # type: ignore[return-value]


def _sync_order_after_completion(tx, order_id: int) -> None:
    tx.execute("UPDATE ORDERS SET Order_Status = 'Processing' WHERE Order_ID = %s AND Order_Status = 'Placed'",
               (order_id,))


def create_payment(order_id: int, method: str, status: str, pay_date: date, amount: Any) -> int:
    method, status, pay_date, amount = _clean(method, status, pay_date, amount)
    if status == "Refunded":
        raise BusinessRuleError("A new payment cannot start as 'Refunded'.")
    try:
        order_id = clean_int(order_id, minimum=1)
    except ValueError:
        raise ValidationError("Order is required.") from None
    with transaction() as tx:
        order = tx.query_one("SELECT Order_ID, Order_Status, Total_Amount FROM ORDERS WHERE Order_ID = %s FOR UPDATE",
                             (order_id,))
        if order is None:
            raise ValidationError("Order: the selected record does not exist.")
        if order["Order_Status"] == "Cancelled":
            raise BusinessRuleError("A cancelled order cannot receive a payment.")
        if tx.query_one("SELECT 1 AS x FROM PAYMENT WHERE Order_ID = %s", (order_id,)):
            raise IntegrityViolation(
                "This order already has a payment record. Update that record instead "
                "(one payment settles one order).")
        if amount != order["Total_Amount"]:
            raise ValidationError(f"Amount must equal the order total ({order['Total_Amount']}).")
        _, payment_id = tx.execute(
            "INSERT INTO PAYMENT (Order_ID, Payment_Date, Payment_Method, Amount, Payment_Status) "
            "VALUES (%s, %s, %s, %s, %s)", (order_id, pay_date, method, amount, status))
        if status == "Completed":
            _sync_order_after_completion(tx, order_id)
        return payment_id


def update_payment(payment_id: int, method: str, status: str, pay_date: date, amount: Any) -> None:
    method, status, pay_date, amount = _clean(method, status, pay_date, amount)
    with transaction() as tx:
        pay = tx.query_one("SELECT * FROM PAYMENT WHERE Payment_ID = %s FOR UPDATE", (payment_id,))
        if pay is None:
            raise NotFoundError(f"Payment #{payment_id} was not found.")
        order = tx.query_one("SELECT Order_Status, Total_Amount FROM ORDERS WHERE Order_ID = %s FOR UPDATE",
                             (pay["Order_ID"],))
        if status != pay["Payment_Status"] and status not in ALLOWED_TRANSITIONS[pay["Payment_Status"]]:
            allowed = ", ".join(sorted(ALLOWED_TRANSITIONS[pay["Payment_Status"]])) or "none (final)"
            raise BusinessRuleError(
                f"A '{pay['Payment_Status']}' payment cannot become '{status}'. Allowed next status: {allowed}.")
        if pay["Payment_Status"] in ("Completed", "Refunded"):
            if (method, amount, pay_date) != (pay["Payment_Method"], pay["Amount"], pay["Payment_Date"]):
                raise BusinessRuleError("Method, date and amount of a completed payment cannot be changed; "
                                        "only its status can move to 'Refunded'.")
        elif amount != order["Total_Amount"]:
            raise ValidationError(f"Amount must equal the order total ({order['Total_Amount']}).")
        if status == "Completed" and order["Order_Status"] == "Cancelled":
            raise BusinessRuleError("The order is cancelled, so its payment cannot be completed.")
        tx.execute("UPDATE PAYMENT SET Payment_Date = %s, Payment_Method = %s, Amount = %s, Payment_Status = %s "
                   "WHERE Payment_ID = %s", (pay_date, method, amount, status, payment_id))
        if status == "Completed":
            _sync_order_after_completion(tx, pay["Order_ID"])


def delete_payment(payment_id: int) -> None:
    with transaction() as tx:
        pay = tx.query_one("SELECT Payment_Status FROM PAYMENT WHERE Payment_ID = %s FOR UPDATE", (payment_id,))
        if pay is None:
            raise NotFoundError(f"Payment #{payment_id} was not found.")
        if pay["Payment_Status"] in ("Completed", "Refunded"):
            raise BusinessRuleError(
                f"A '{pay['Payment_Status']}' payment is a financial record and cannot be deleted. "
                "Only Pending or Failed payments can be removed.")
        tx.execute("DELETE FROM PAYMENT WHERE Payment_ID = %s", (payment_id,))


def get_payment(payment_id: int) -> dict[str, Any]:
    row = query_one("SELECT * FROM PAYMENT WHERE Payment_ID = %s", (payment_id,))
    if row is None:
        raise NotFoundError(f"Payment #{payment_id} was not found.")
    return row


def list_payments(search: str = "", status: str | None = None, method: str | None = None,
                  order_by: str = "Payment_ID", descending: bool = True, limit: int = 50,
                  offset: int = 0) -> tuple[list[dict[str, Any]], int]:
    where, params = [], []
    if search and search.strip():
        term = _like_term(search.strip())
        where.append("(CAST(p.Payment_ID AS CHAR) LIKE %s OR CAST(p.Order_ID AS CHAR) LIKE %s OR c.Name LIKE %s)")
        params.extend([term] * 3)
    if status:
        where.append("p.Payment_Status = %s")
        params.append(clean_choice(status, PAYMENT_STATUSES))
    if method:
        where.append("p.Payment_Method = %s")
        params.append(clean_choice(method, PAYMENT_METHODS))
    where_sql = (" WHERE " + " AND ".join(where)) if where else ""
    from_sql = ("PAYMENT p JOIN ORDERS o ON o.Order_ID = p.Order_ID "
                "JOIN CUSTOMER c ON c.Customer_ID = o.Customer_ID")
    col = order_by if order_by in SORT_COLUMNS else "Payment_ID"
    total = scalar(f"SELECT COUNT(*) FROM {from_sql}{where_sql}", params) or 0
    rows = query(
        "SELECT p.Payment_ID AS Payment_ID, p.Order_ID AS Order_ID, c.Name AS Customer, "
        "p.Payment_Date AS Payment_Date, p.Payment_Method AS Method, p.Amount AS Amount, "
        "p.Payment_Status AS Status, o.Total_Amount AS Order_Total "
        f"FROM {from_sql}{where_sql} ORDER BY `{col}` {'DESC' if descending else 'ASC'} LIMIT %s OFFSET %s",
        [*params, max(1, min(int(limit), 500)), max(0, int(offset))])
    return rows, int(total)


def payment_choices() -> list[tuple[int, str]]:
    return [(r["id"], r["label"]) for r in query(
        "SELECT Payment_ID AS id, CONCAT('Payment ', Payment_ID, ' - order ', Order_ID, ' (', Payment_Status, ', ', "
        "Amount, ')') AS label FROM PAYMENT ORDER BY Payment_ID DESC")]


def orders_without_payment() -> list[tuple[int, str]]:
    return [(r["id"], r["label"]) for r in query(
        "SELECT o.Order_ID AS id, CONCAT('Order ', o.Order_ID, ' - ', c.Name, ' (', o.Total_Amount, ')') AS label "
        "FROM ORDERS o JOIN CUSTOMER c ON c.Customer_ID = o.Customer_ID "
        "LEFT JOIN PAYMENT p ON p.Order_ID = o.Order_ID "
        "WHERE p.Payment_ID IS NULL AND o.Order_Status <> 'Cancelled' ORDER BY o.Order_ID DESC")]
