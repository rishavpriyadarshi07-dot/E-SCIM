"""Shipments and deliveries.

Rules (see also the lifecycle summary in order_service.py)
* The FIRST live shipment of an order reserves the stock: creating it deducts
  every order item from the chosen warehouse (atomically; fails if stock is
  short). Further shipments of the same order (split delivery) never deduct again.
* Shipment status only moves forward:  Packed -> In Transit -> Delivered.
  'Cancelled' is set by order_service.cancel_order().
  Moving to 'In Transit' needs a carrier, a tracking number and a ship date and
  sets the order to 'Shipped'.
* 'Delivered' is reached by recording a delivery (record_delivery); when every
  live shipment of the order is delivered the order becomes 'Delivered'.
* Order and warehouse of a shipment are fixed after creation (changing the
  warehouse would silently move stock).
* Only 'Cancelled' shipments may be deleted (their stock was already restored).
"""
from __future__ import annotations

from datetime import date
from typing import Any

from database.connection import query, query_one, scalar, transaction
from database.errors import BusinessRuleError, NotFoundError, ValidationError
from services import inventory_service
from services.base import _like_term
from services.entities import DELIVERY_STATUSES, SHIPMENT_STATUSES
from services.validators import (clean_choice, clean_date, clean_int, clean_text, is_blank)

SORT_COLUMNS = ("Shipment_ID", "Order_ID", "Warehouse", "Carrier", "Tracking_Number", "Status", "Shipment_Date")
FORWARD = {"Packed": {"Packed", "In Transit"}, "In Transit": {"In Transit"}}


def _clean_shipment_fields(carrier, tracking, ship_date) -> tuple[str | None, str | None, date | None]:
    problems: list[str] = []
    try:
        carrier = None if is_blank(carrier) else clean_text(carrier, max_len=100)
    except ValueError as exc:
        problems.append(f"Carrier {exc}.")
    try:
        tracking = None if is_blank(tracking) else clean_text(tracking, max_len=100)
    except ValueError as exc:
        problems.append(f"Tracking number {exc}.")
    try:
        ship_date = None if is_blank(ship_date) else clean_date(ship_date)
    except ValueError as exc:
        problems.append(f"Shipment date {exc}.")
    if problems:
        raise ValidationError(problems)
    return carrier, tracking, ship_date


def _require_dispatch_details(carrier, tracking, ship_date) -> None:
    missing = [n for n, v in (("carrier", carrier), ("tracking number", tracking), ("shipment date", ship_date))
               if v is None]
    if missing:
        raise ValidationError(f"A shipment that is 'In Transit' needs a {', a '.join(missing)}.")


def _tracking_in_use(tx, tracking: str | None, own_id: int | None) -> bool:
    if tracking is None:
        return False
    sql, params = "SELECT Shipment_ID FROM SHIPMENT WHERE Tracking_Number = %s", [tracking]
    if own_id:
        sql += " AND Shipment_ID <> %s"
        params.append(own_id)
    return tx.query_one(sql, params) is not None


def _mark_order_shipped(tx, order_id: int) -> None:
    tx.execute("UPDATE ORDERS SET Order_Status = 'Shipped' WHERE Order_ID = %s AND Order_Status IN ('Placed','Processing')",
               (order_id,))


def create_shipment(order_id: int, warehouse_id: int, carrier=None, tracking=None,
                    status: str = "Packed", ship_date=None) -> int:
    try:
        order_id = clean_int(order_id, minimum=1)
        warehouse_id = clean_int(warehouse_id, minimum=1)
        status = clean_choice(status, ("Packed", "In Transit"))
    except ValueError as exc:
        raise ValidationError(f"Shipment details are invalid: {exc}.") from None
    carrier, tracking, ship_date = _clean_shipment_fields(carrier, tracking, ship_date)
    if status == "In Transit":
        _require_dispatch_details(carrier, tracking, ship_date)

    with transaction() as tx:
        order = tx.query_one("SELECT Order_ID, Order_Status FROM ORDERS WHERE Order_ID = %s FOR UPDATE", (order_id,))
        if order is None:
            raise ValidationError("Order: the selected record does not exist.")
        if order["Order_Status"] in ("Cancelled", "Delivered"):
            raise BusinessRuleError(f"A '{order['Order_Status']}' order cannot get a new shipment.")
        if tx.query_one("SELECT 1 AS x FROM WAREHOUSE WHERE Warehouse_ID = %s", (warehouse_id,)) is None:
            raise ValidationError("Warehouse: the selected record does not exist.")
        if _tracking_in_use(tx, tracking, None):
            raise ValidationError(f"Tracking number '{tracking}' is already used by another shipment.")

        live = tx.query_one("SELECT COUNT(*) AS n FROM SHIPMENT WHERE Order_ID = %s AND Shipment_Status <> 'Cancelled'",
                            (order_id,))["n"]
        if live == 0:  # first shipment -> reserve the stock, exactly once
            inventory_service.deduct_items(tx, warehouse_id, inventory_service.order_quantities(tx, order_id))
        _, shipment_id = tx.execute(
            "INSERT INTO SHIPMENT (Order_ID, Warehouse_ID, Carrier, Tracking_Number, Shipment_Status, Shipment_Date) "
            "VALUES (%s, %s, %s, %s, %s, %s)", (order_id, warehouse_id, carrier, tracking, status, ship_date))
        if status == "In Transit":
            _mark_order_shipped(tx, order_id)
        return shipment_id


def update_shipment(shipment_id: int, carrier=None, tracking=None, status: str | None = None, ship_date=None) -> None:
    carrier, tracking, ship_date = _clean_shipment_fields(carrier, tracking, ship_date)
    with transaction() as tx:
        ship = tx.query_one("SELECT * FROM SHIPMENT WHERE Shipment_ID = %s FOR UPDATE", (shipment_id,))
        if ship is None:
            raise NotFoundError(f"Shipment #{shipment_id} was not found.")
        current = ship["Shipment_Status"]
        status = status or current
        if current in ("Delivered", "Cancelled"):
            raise BusinessRuleError(f"A '{current}' shipment is closed and cannot be edited.")
        if status not in SHIPMENT_STATUSES:
            raise ValidationError(f"Shipment status must be one of: {', '.join(SHIPMENT_STATUSES)}.")
        if status not in FORWARD[current]:
            raise BusinessRuleError(
                f"A shipment can only move forward (Packed -> In Transit). 'Delivered' is set by recording "
                f"the delivery and 'Cancelled' by cancelling the order; '{current}' -> '{status}' is not allowed.")
        if status == "In Transit":
            _require_dispatch_details(carrier, tracking, ship_date)
        if _tracking_in_use(tx, tracking, shipment_id):
            raise ValidationError(f"Tracking number '{tracking}' is already used by another shipment.")
        tx.execute("UPDATE SHIPMENT SET Carrier = %s, Tracking_Number = %s, Shipment_Status = %s, Shipment_Date = %s "
                   "WHERE Shipment_ID = %s", (carrier, tracking, status, ship_date, shipment_id))
        if status == "In Transit":
            _mark_order_shipped(tx, ship["Order_ID"])


def delete_shipment(shipment_id: int) -> None:
    with transaction() as tx:
        ship = tx.query_one("SELECT Shipment_Status FROM SHIPMENT WHERE Shipment_ID = %s FOR UPDATE", (shipment_id,))
        if ship is None:
            raise NotFoundError(f"Shipment #{shipment_id} was not found.")
        if ship["Shipment_Status"] != "Cancelled":
            raise BusinessRuleError(
                f"Only cancelled shipments can be deleted (this one is '{ship['Shipment_Status']}'). "
                "Cancel the order first so the stock is restored.")
        tx.execute("DELETE FROM SHIPMENT WHERE Shipment_ID = %s", (shipment_id,))


# ---------------------------------------------------------------------- delivery
def record_delivery(shipment_id: int, delivery_date, status: str, address: str) -> int:
    """Create or update the single delivery record of a shipment (1:1)."""
    problems: list[str] = []
    try:
        delivery_date = clean_date(delivery_date)
    except ValueError as exc:
        problems.append(f"Delivery date {exc}.")
    try:
        status = clean_choice(status, DELIVERY_STATUSES)
    except ValueError as exc:
        problems.append(f"Delivery status {exc}.")
    try:
        address = clean_text(address or "", max_len=255)
        if not address:
            problems.append("Delivery address is required.")
    except ValueError as exc:
        problems.append(f"Delivery address {exc}.")
    if problems:
        raise ValidationError(problems)

    with transaction() as tx:
        ship = tx.query_one("SELECT Shipment_ID, Order_ID, Shipment_Status FROM SHIPMENT WHERE Shipment_ID = %s FOR UPDATE",
                            (shipment_id,))
        if ship is None:
            raise ValidationError("Shipment: the selected record does not exist.")
        if ship["Shipment_Status"] == "Cancelled":
            raise BusinessRuleError("A cancelled shipment cannot have a delivery record.")
        existing = tx.query_one("SELECT Delivery_ID, Delivery_Status FROM DELIVERY WHERE Shipment_ID = %s FOR UPDATE",
                                (shipment_id,))
        if existing and existing["Delivery_Status"] == "Delivered":
            raise BusinessRuleError("This delivery is already marked 'Delivered' and cannot be changed.")
        if status == "Delivered" and ship["Shipment_Status"] != "In Transit":
            raise BusinessRuleError(
                f"Only a shipment that is 'In Transit' can be delivered (this one is '{ship['Shipment_Status']}'). "
                "Dispatch it first.")
        if existing:
            tx.execute("UPDATE DELIVERY SET Delivery_Date = %s, Delivery_Status = %s, Delivery_Address = %s "
                       "WHERE Delivery_ID = %s", (delivery_date, status, address, existing["Delivery_ID"]))
            delivery_id = existing["Delivery_ID"]
        else:
            _, delivery_id = tx.execute(
                "INSERT INTO DELIVERY (Shipment_ID, Delivery_Date, Delivery_Status, Delivery_Address) "
                "VALUES (%s, %s, %s, %s)", (shipment_id, delivery_date, status, address))
        if status == "Delivered":
            tx.execute("UPDATE SHIPMENT SET Shipment_Status = 'Delivered' WHERE Shipment_ID = %s", (shipment_id,))
            pending = tx.query_one(
                "SELECT COUNT(*) AS n FROM SHIPMENT WHERE Order_ID = %s AND Shipment_Status NOT IN ('Delivered','Cancelled')",
                (ship["Order_ID"],))["n"]
            if pending == 0:
                tx.execute("UPDATE ORDERS SET Order_Status = 'Delivered' WHERE Order_ID = %s", (ship["Order_ID"],))
        return delivery_id


def delete_delivery(delivery_id: int) -> None:
    with transaction() as tx:
        row = tx.query_one("SELECT Delivery_Status FROM DELIVERY WHERE Delivery_ID = %s FOR UPDATE", (delivery_id,))
        if row is None:
            raise NotFoundError(f"Delivery #{delivery_id} was not found.")
        if row["Delivery_Status"] == "Delivered":
            raise BusinessRuleError("A completed ('Delivered') delivery record cannot be deleted.")
        tx.execute("DELETE FROM DELIVERY WHERE Delivery_ID = %s", (delivery_id,))


# ------------------------------------------------------------------------ reads
def get_shipment(shipment_id: int) -> dict[str, Any]:
    row = query_one("SELECT * FROM SHIPMENT WHERE Shipment_ID = %s", (shipment_id,))
    if row is None:
        raise NotFoundError(f"Shipment #{shipment_id} was not found.")
    return row


def get_delivery_for_shipment(shipment_id: int) -> dict[str, Any] | None:
    return query_one("SELECT * FROM DELIVERY WHERE Shipment_ID = %s", (shipment_id,))


def customer_address_for_order(order_id: int) -> str:
    return scalar("SELECT c.Address FROM ORDERS o JOIN CUSTOMER c ON c.Customer_ID = o.Customer_ID "
                  "WHERE o.Order_ID = %s", (order_id,)) or ""


def list_shipments(search: str = "", status: str | None = None, carrier: str | None = None,
                   order_by: str = "Shipment_ID", descending: bool = True, limit: int = 50,
                   offset: int = 0) -> tuple[list[dict[str, Any]], int]:
    where, params = [], []
    if search and search.strip():
        term = _like_term(search.strip())
        where.append("(s.Tracking_Number LIKE %s OR s.Carrier LIKE %s OR CAST(s.Shipment_ID AS CHAR) LIKE %s "
                     "OR CAST(s.Order_ID AS CHAR) LIKE %s)")
        params.extend([term] * 4)
    if status:
        where.append("s.Shipment_Status = %s")
        params.append(clean_choice(status, SHIPMENT_STATUSES))
    if carrier:
        where.append("s.Carrier = %s")
        params.append(carrier)
    where_sql = (" WHERE " + " AND ".join(where)) if where else ""
    from_sql = ("SHIPMENT s JOIN WAREHOUSE w ON w.Warehouse_ID = s.Warehouse_ID "
                "LEFT JOIN DELIVERY d ON d.Shipment_ID = s.Shipment_ID")
    col = order_by if order_by in SORT_COLUMNS else "Shipment_ID"
    total = scalar(f"SELECT COUNT(*) FROM {from_sql}{where_sql}", params) or 0
    rows = query(
        "SELECT s.Shipment_ID AS Shipment_ID, s.Order_ID AS Order_ID, w.Warehouse_Name AS Warehouse, "
        "s.Carrier AS Carrier, s.Tracking_Number AS Tracking_Number, s.Shipment_Status AS Status, "
        "s.Shipment_Date AS Shipment_Date, d.Delivery_Status AS Delivery_Status, d.Delivery_Date AS Delivery_Date "
        f"FROM {from_sql}{where_sql} ORDER BY `{col}` {'DESC' if descending else 'ASC'} LIMIT %s OFFSET %s",
        [*params, max(1, min(int(limit), 500)), max(0, int(offset))])
    return rows, int(total)


def list_deliveries(limit: int = 100) -> list[dict[str, Any]]:
    return query(
        "SELECT d.Delivery_ID AS Delivery_ID, d.Shipment_ID AS Shipment_ID, s.Order_ID AS Order_ID, "
        "d.Delivery_Date AS Delivery_Date, d.Delivery_Status AS Status, d.Delivery_Address AS Delivery_Address "
        "FROM DELIVERY d JOIN SHIPMENT s ON s.Shipment_ID = d.Shipment_ID ORDER BY d.Delivery_ID DESC LIMIT %s",
        (int(limit),))


def shipment_choices(statuses: tuple[str, ...] | None = None) -> list[tuple[int, str]]:
    sql = ("SELECT Shipment_ID AS id, CONCAT('Shipment ', Shipment_ID, ' - order ', Order_ID, ' (', Shipment_Status, ')') "
           "AS label FROM SHIPMENT")
    params: list[Any] = []
    if statuses:
        sql += f" WHERE Shipment_Status IN ({', '.join(['%s'] * len(statuses))})"
        params = list(statuses)
    return [(r["id"], r["label"]) for r in query(sql + " ORDER BY Shipment_ID DESC", params)]


def delivery_choices() -> list[tuple[int, str]]:
    return [(r["id"], r["label"]) for r in query(
        "SELECT Delivery_ID AS id, CONCAT('Delivery ', Delivery_ID, ' - shipment ', Shipment_ID, ' (', "
        "Delivery_Status, ')') AS label FROM DELIVERY ORDER BY Delivery_ID DESC")]


def carriers() -> list[str]:
    return [r["Carrier"] for r in query(
        "SELECT DISTINCT Carrier FROM SHIPMENT WHERE Carrier IS NOT NULL ORDER BY Carrier")]


def orders_for_new_shipment() -> list[tuple[int, str]]:
    return [(r["id"], r["label"]) for r in query(
        "SELECT o.Order_ID AS id, CONCAT('Order ', o.Order_ID, ' - ', c.Name, ' (', o.Order_Status, ')') AS label "
        "FROM ORDERS o JOIN CUSTOMER c ON c.Customer_ID = o.Customer_ID "
        "WHERE o.Order_Status IN ('Placed','Processing','Shipped') ORDER BY o.Order_ID DESC")]
