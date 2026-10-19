"""Order management - the core workflow of E-SCIM.

ORDER LIFECYCLE (the rules this module enforces)
------------------------------------------------
1. place_order()      One transaction creates: ORDERS + ORDER_ITEM rows, the
                      stock deduction, the first SHIPMENT ('Packed', from the
                      chosen warehouse) and, optionally, the PAYMENT record.
                      Status: 'Processing' if the payment is Completed, else 'Placed'.
                      If anything fails, EVERYTHING is rolled back.
2. Stock is deducted exactly ONCE per order - when its first shipment record is
   created (place_order does this for you). Extra shipments of the same order
   (split deliveries) never deduct again; editing items adjusts stock only by the
   difference; cancelling restores it once.
3. Dispatch / delivery (shipment_service) moves the order to 'Shipped' and
   'Delivered'.
4. cancel_order()     Allowed while 'Placed' / 'Processing' and the shipment is
                      still 'Packed'. Restores stock, cancels the shipment and
                      marks the payment Refunded (was Completed) or Failed (was
                      Pending). These are database records only - no external
                      payment system exists in this project.
5. delete_order()     Only a 'Cancelled' order may be deleted (its stock was
                      already restored); its items / payment / shipments go with
                      it through the schema's ON DELETE CASCADE.
6. Items can be added / changed / removed only while the order is open (see
   _open_order_context); paid or dispatched orders are locked.
"""
from __future__ import annotations

from datetime import date
from decimal import Decimal
from typing import Any

from database.connection import Tx, query, query_one, scalar, transaction
from database.errors import (BusinessRuleError, IntegrityViolation, NotFoundError,
                             ValidationError)
from services import inventory_service
from services.base import _like_term
from services.entities import ORDER_STATUSES, PAYMENT_METHODS
from services.validators import clean_choice, clean_date, clean_int

OPEN_STATUSES = ("Placed", "Processing")
ORDER_SORT_COLUMNS = ("Order_ID", "Customer", "Order_Date", "Status", "Total_Amount")


# ------------------------------------------------------------------ helpers
def _clean_items(items: list[dict[str, Any]]) -> dict[int, int]:
    """Validate cart lines and merge duplicate products. -> {product_id: quantity}"""
    if not items:
        raise ValidationError("An order needs at least one item.")
    wanted: dict[int, int] = {}
    problems: list[str] = []
    for n, line in enumerate(items, start=1):
        try:
            product_id = clean_int(line.get("product_id"), minimum=1)
            qty = clean_int(line.get("quantity"), minimum=1, maximum=100_000)
        except ValueError as exc:
            problems.append(f"Item {n}: product and quantity must be valid ({exc}).")
            continue
        wanted[product_id] = wanted.get(product_id, 0) + qty
    if problems:
        raise ValidationError(problems)
    return wanted


def _lock_order(tx: Tx, order_id: int) -> dict[str, Any]:
    order = tx.query_one("SELECT * FROM ORDERS WHERE Order_ID = %s FOR UPDATE", (order_id,))
    if order is None:
        raise NotFoundError(f"Order #{order_id} was not found.")
    return order


def _allocation_warehouse(tx: Tx, order_id: int) -> int | None:
    """Warehouse that holds this order's stock = warehouse of its first live shipment."""
    row = tx.query_one(
        "SELECT Warehouse_ID FROM SHIPMENT WHERE Order_ID = %s AND Shipment_Status <> 'Cancelled' "
        "ORDER BY Shipment_ID LIMIT 1", (order_id,))
    return row["Warehouse_ID"] if row else None


# The five write steps of place_order are separate functions so that the
# transaction tests can make one of them fail and prove the rollback.
def _insert_order(tx: Tx, customer_id: int, order_date: date, status: str, total: Decimal) -> int:
    _, order_id = tx.execute(
        "INSERT INTO ORDERS (Customer_ID, Order_Date, Order_Status, Total_Amount) VALUES (%s, %s, %s, %s)",
        (customer_id, order_date, status, total))
    return order_id


def _insert_items(tx: Tx, order_id: int, lines: list[tuple[int, int, Decimal]]) -> None:
    for product_id, qty, unit_price in lines:
        tx.execute(
            "INSERT INTO ORDER_ITEM (Order_ID, Product_ID, Quantity, Unit_Price, Subtotal) "
            "VALUES (%s, %s, %s, %s, %s)",
            (order_id, product_id, qty, unit_price, unit_price * qty))


def _deduct_stock(tx: Tx, warehouse_id: int, wanted: dict[int, int]) -> None:
    inventory_service.deduct_items(tx, warehouse_id, wanted)


def _insert_shipment(tx: Tx, order_id: int, warehouse_id: int) -> int:
    _, shipment_id = tx.execute(
        "INSERT INTO SHIPMENT (Order_ID, Warehouse_ID, Carrier, Tracking_Number, Shipment_Status, Shipment_Date) "
        "VALUES (%s, %s, NULL, NULL, 'Packed', NULL)", (order_id, warehouse_id))
    return shipment_id


def _insert_payment(tx: Tx, order_id: int, order_date: date, method: str, status: str, amount: Decimal) -> int:
    _, payment_id = tx.execute(
        "INSERT INTO PAYMENT (Order_ID, Payment_Date, Payment_Method, Amount, Payment_Status) "
        "VALUES (%s, %s, %s, %s, %s)", (order_id, order_date, method, amount, status))
    return payment_id


# --------------------------------------------------------------------- create
def check_availability(items: list[dict[str, Any]], warehouse_id: int) -> list[dict[str, Any]]:
    """Per-line stock check for the order form (read only, no locks)."""
    wanted = _clean_items(items)
    have = inventory_service.availability(list(wanted), warehouse_id)
    names = {r["Product_ID"]: r["Product_Name"] for r in query(
        f"SELECT Product_ID, Product_Name FROM PRODUCT WHERE Product_ID IN ({', '.join(['%s'] * len(wanted))})",
        list(wanted))}
    return [{"Product_ID": pid, "Product": names.get(pid, f"#{pid}"), "Requested": qty,
             "Available": have.get(pid, 0), "OK": have.get(pid, 0) >= qty}
            for pid, qty in wanted.items()]


def place_order(customer_id: int, items: list[dict[str, Any]], warehouse_id: int, *,
                payment_method: str | None = None, payment_status: str = "Pending",
                order_date: date | None = None) -> int:
    """Create a complete order atomically and return its Order_ID.

    ``items`` is a list of ``{"product_id": int, "quantity": int}``.
    Raises :class:`InsufficientStockError` (nothing is written) when stock is short.
    """
    wanted = _clean_items(items)
    try:
        customer_id = clean_int(customer_id, minimum=1)
        warehouse_id = clean_int(warehouse_id, minimum=1)
        when = clean_date(order_date or date.today())
        if payment_method:
            payment_method = clean_choice(payment_method, PAYMENT_METHODS)
            payment_status = clean_choice(payment_status, ("Pending", "Completed"))
    except ValueError as exc:
        raise ValidationError(f"Invalid order details: {exc}.") from None

    with transaction() as tx:                                   # BEGIN
        if tx.query_one("SELECT 1 AS x FROM CUSTOMER WHERE Customer_ID = %s", (customer_id,)) is None:
            raise ValidationError("Customer: the selected record does not exist.")
        if tx.query_one("SELECT 1 AS x FROM WAREHOUSE WHERE Warehouse_ID = %s", (warehouse_id,)) is None:
            raise ValidationError("Warehouse: the selected record does not exist.")

        marks = ", ".join(["%s"] * len(wanted))
        prices = {r["Product_ID"]: r["Price"] for r in tx.query(
            f"SELECT Product_ID, Price FROM PRODUCT WHERE Product_ID IN ({marks})", list(wanted))}
        missing = [pid for pid in wanted if pid not in prices]
        if missing:
            raise ValidationError(f"Product(s) {', '.join(map(str, missing))} do not exist.")

        inventory_service.ensure_stock(tx, warehouse_id, wanted)   # fail fast, locks stock rows

        lines = [(pid, qty, prices[pid]) for pid, qty in wanted.items()]
        total = sum((price * qty for _, qty, price in lines), Decimal("0.00"))
        status = "Processing" if (payment_method and payment_status == "Completed") else "Placed"

        order_id = _insert_order(tx, customer_id, when, status, total)
        _insert_items(tx, order_id, lines)
        _deduct_stock(tx, warehouse_id, wanted)
        _insert_shipment(tx, order_id, warehouse_id)
        if payment_method:
            _insert_payment(tx, order_id, when, payment_method, payment_status, total)
        return order_id                                           # COMMIT happens on leaving the block


# ----------------------------------------------------------------------- read
def get_order_details(order_id: int) -> dict[str, Any]:
    """Everything connected to one order (uses JOINs): customer, items, payment, shipments, delivery."""
    order = query_one(
        "SELECT o.Order_ID, o.Order_Date, o.Order_Status, o.Total_Amount, c.Customer_ID, "
        "c.Name AS Customer_Name, c.Email AS Customer_Email, c.Phone AS Customer_Phone, "
        "c.Address AS Customer_Address FROM ORDERS o JOIN CUSTOMER c ON c.Customer_ID = o.Customer_ID "
        "WHERE o.Order_ID = %s", (order_id,))
    if order is None:
        raise NotFoundError(f"Order #{order_id} was not found.")
    items = query(
        "SELECT oi.Order_Item_ID, oi.Product_ID, p.Product_Name, oi.Quantity, oi.Unit_Price, oi.Subtotal "
        "FROM ORDER_ITEM oi JOIN PRODUCT p ON p.Product_ID = oi.Product_ID "
        "WHERE oi.Order_ID = %s ORDER BY oi.Order_Item_ID", (order_id,))
    payment = query_one("SELECT * FROM PAYMENT WHERE Order_ID = %s", (order_id,))
    shipments = query(
        "SELECT s.Shipment_ID, s.Warehouse_ID, w.Warehouse_Name, s.Carrier, s.Tracking_Number, "
        "s.Shipment_Status, s.Shipment_Date, d.Delivery_ID, d.Delivery_Date, d.Delivery_Status, "
        "d.Delivery_Address FROM SHIPMENT s JOIN WAREHOUSE w ON w.Warehouse_ID = s.Warehouse_ID "
        "LEFT JOIN DELIVERY d ON d.Shipment_ID = s.Shipment_ID WHERE s.Order_ID = %s ORDER BY s.Shipment_ID",
        (order_id,))
    items_total = sum((i["Subtotal"] for i in items), Decimal("0.00"))
    return {"order": order, "items": items, "payment": payment, "shipments": shipments,
            "items_total": items_total, "total_matches": items_total == order["Total_Amount"]}


def list_orders(search: str = "", status: str | None = None, date_from: date | None = None,
                date_to: date | None = None, customer_id: int | None = None,
                order_by: str = "Order_ID", descending: bool = True,
                limit: int = 50, offset: int = 0) -> tuple[list[dict[str, Any]], int]:
    where, params = [], []
    if search and search.strip():
        term = _like_term(search.strip())
        where.append("(CAST(o.Order_ID AS CHAR) LIKE %s OR c.Name LIKE %s OR c.Email LIKE %s "
                     "OR o.Order_Status LIKE %s)")
        params.extend([term] * 4)
    if status:
        where.append("o.Order_Status = %s")
        params.append(clean_choice(status, ORDER_STATUSES))
    if date_from:
        where.append("o.Order_Date >= %s")
        params.append(clean_date(date_from))
    if date_to:
        where.append("o.Order_Date <= %s")
        params.append(clean_date(date_to))
    if customer_id:
        where.append("o.Customer_ID = %s")
        params.append(int(customer_id))
    where_sql = (" WHERE " + " AND ".join(where)) if where else ""
    order_col = order_by if order_by in ORDER_SORT_COLUMNS else "Order_ID"
    direction = "DESC" if descending else "ASC"
    from_sql = ("ORDERS o JOIN CUSTOMER c ON c.Customer_ID = o.Customer_ID "
                "LEFT JOIN PAYMENT pay ON pay.Order_ID = o.Order_ID")
    total = scalar(f"SELECT COUNT(*) FROM {from_sql}{where_sql}", params) or 0
    rows = query(
        "SELECT o.Order_ID AS Order_ID, c.Name AS Customer, o.Order_Date AS Order_Date, "
        "o.Order_Status AS Status, o.Total_Amount AS Total_Amount, "
        "(SELECT COUNT(*) FROM ORDER_ITEM oi WHERE oi.Order_ID = o.Order_ID) AS Items, "
        "pay.Payment_Status AS Payment, "
        "(SELECT s.Shipment_Status FROM SHIPMENT s WHERE s.Order_ID = o.Order_ID "
        " ORDER BY s.Shipment_ID DESC LIMIT 1) AS Shipment "
        f"FROM {from_sql}{where_sql} ORDER BY `{order_col}` {direction}, Order_ID DESC LIMIT %s OFFSET %s",
        [*params, max(1, min(int(limit), 500)), max(0, int(offset))])
    return rows, int(total)


def order_choices(statuses: tuple[str, ...] | None = None) -> list[tuple[int, str]]:
    sql = ("SELECT o.Order_ID AS id, CONCAT('Order ', o.Order_ID, ' - ', c.Name, ' (', o.Order_Status, ', ', "
           "o.Total_Amount, ')') AS label FROM ORDERS o JOIN CUSTOMER c ON c.Customer_ID = o.Customer_ID")
    params: list[Any] = []
    if statuses:
        sql += f" WHERE o.Order_Status IN ({', '.join(['%s'] * len(statuses))})"
        params = list(statuses)
    return [(r["id"], r["label"]) for r in query(sql + " ORDER BY o.Order_ID DESC", params)]


# --------------------------------------------------------------------- update
def update_order(order_id: int, *, order_date: date | None = None, order_status: str | None = None) -> None:
    """Edit the order date and/or switch between 'Placed' and 'Processing'.

    Shipped / Delivered / Cancelled are reached only through shipments,
    deliveries and cancel_order(), so the status always matches reality.
    """
    with transaction() as tx:
        order = _lock_order(tx, order_id)
        sets, params = [], []
        if order_date is not None:
            try:
                sets.append("Order_Date = %s")
                params.append(clean_date(order_date))
            except ValueError as exc:
                raise ValidationError(f"Order date {exc}.") from None
        if order_status is not None and order_status != order["Order_Status"]:
            try:
                clean_choice(order_status, ORDER_STATUSES)
            except ValueError as exc:
                raise ValidationError(f"Order status {exc}.") from None
            if order["Order_Status"] not in OPEN_STATUSES or order_status not in OPEN_STATUSES:
                raise BusinessRuleError(
                    "Status can only be switched manually between 'Placed' and 'Processing'. "
                    "'Shipped' and 'Delivered' follow from shipments/deliveries, and "
                    "'Cancelled' is set with the Cancel action.")
            sets.append("Order_Status = %s")
            params.append(order_status)
        if sets:
            tx.execute(f"UPDATE ORDERS SET {', '.join(sets)} WHERE Order_ID = %s", [*params, order_id])


def cancel_order(order_id: int) -> dict[str, Any]:
    """Cancel an open order and put its stock back. Returns what was done."""
    with transaction() as tx:
        order = _lock_order(tx, order_id)
        if order["Order_Status"] not in OPEN_STATUSES:
            raise BusinessRuleError(
                f"Order {order_id} is '{order['Order_Status']}' and can no longer be cancelled "
                "(only 'Placed' or 'Processing' orders can).")
        shipments = tx.query(
            "SELECT Shipment_ID, Warehouse_ID, Shipment_Status FROM SHIPMENT "
            "WHERE Order_ID = %s AND Shipment_Status <> 'Cancelled' ORDER BY Shipment_ID FOR UPDATE", (order_id,))
        if any(s["Shipment_Status"] != "Packed" for s in shipments):
            raise BusinessRuleError("This order has already been dispatched, so it cannot be cancelled.")
        restored_to = None
        if shipments:
            restored_to = shipments[0]["Warehouse_ID"]
            inventory_service.restore_items(tx, restored_to, inventory_service.order_quantities(tx, order_id))
            tx.execute("UPDATE SHIPMENT SET Shipment_Status = 'Cancelled' "
                       "WHERE Order_ID = %s AND Shipment_Status <> 'Cancelled'", (order_id,))
        tx.execute(
            "UPDATE PAYMENT SET Payment_Status = CASE Payment_Status WHEN 'Completed' THEN 'Refunded' "
            "WHEN 'Pending' THEN 'Failed' ELSE Payment_Status END WHERE Order_ID = %s", (order_id,))
        tx.execute("UPDATE ORDERS SET Order_Status = 'Cancelled' WHERE Order_ID = %s", (order_id,))
        return {"order_id": order_id, "stock_restored": restored_to is not None, "warehouse_id": restored_to}


def delete_impact(order_id: int) -> dict[str, int]:
    """How many connected rows deleting this order would remove (for the confirmation text)."""
    return {
        "items": int(scalar("SELECT COUNT(*) FROM ORDER_ITEM WHERE Order_ID = %s", (order_id,)) or 0),
        "payments": int(scalar("SELECT COUNT(*) FROM PAYMENT WHERE Order_ID = %s", (order_id,)) or 0),
        "shipments": int(scalar("SELECT COUNT(*) FROM SHIPMENT WHERE Order_ID = %s", (order_id,)) or 0),
        "deliveries": int(scalar(
            "SELECT COUNT(*) FROM DELIVERY d JOIN SHIPMENT s ON s.Shipment_ID = d.Shipment_ID "
            "WHERE s.Order_ID = %s", (order_id,)) or 0),
    }


def delete_order(order_id: int) -> None:
    """Delete a CANCELLED order (items, payment, shipments cascade by schema design)."""
    with transaction() as tx:
        order = _lock_order(tx, order_id)
        if order["Order_Status"] != "Cancelled":
            raise BusinessRuleError(
                f"Only cancelled orders can be deleted (order {order_id} is '{order['Order_Status']}'). "
                "Cancel it first so its stock is restored.")
        returns = tx.query_one(
            "SELECT COUNT(*) AS n FROM RETURNS r JOIN ORDER_ITEM oi ON oi.Order_Item_ID = r.Order_Item_ID "
            "WHERE oi.Order_ID = %s", (order_id,))
        if returns and returns["n"]:
            raise IntegrityViolation("This order has return records, so it cannot be deleted.")
        tx.execute("DELETE FROM ORDERS WHERE Order_ID = %s", (order_id,))


# ----------------------------------------------------------------- order items
def _open_order_context(tx: Tx, order_id: int) -> int | None:
    """Lock the order and verify its items may still change. Returns the stock warehouse (or None)."""
    order = _lock_order(tx, order_id)
    if order["Order_Status"] not in OPEN_STATUSES:
        raise BusinessRuleError(
            f"Items can only be changed while the order is Placed or Processing (this order is "
            f"'{order['Order_Status']}').")
    payment = tx.query_one("SELECT Payment_Status FROM PAYMENT WHERE Order_ID = %s FOR UPDATE", (order_id,))
    if payment and payment["Payment_Status"] == "Completed":
        raise BusinessRuleError("The order is already paid, so its items are locked. "
                                "Cancel the order and place a new one instead.")
    live = tx.query("SELECT Shipment_Status FROM SHIPMENT WHERE Order_ID = %s AND Shipment_Status <> 'Cancelled'",
                    (order_id,))
    if any(s["Shipment_Status"] != "Packed" for s in live):
        raise BusinessRuleError("The order has been dispatched, so its items can no longer change.")
    return _allocation_warehouse(tx, order_id)


def _recalculate_total(tx: Tx, order_id: int) -> Decimal:
    total = tx.query_one("SELECT COALESCE(SUM(Subtotal), 0) AS t FROM ORDER_ITEM WHERE Order_ID = %s", (order_id,))["t"]
    tx.execute("UPDATE ORDERS SET Total_Amount = %s WHERE Order_ID = %s", (total, order_id))
    # A still-pending payment follows the new total; paid orders cannot reach this point.
    tx.execute("UPDATE PAYMENT SET Amount = %s WHERE Order_ID = %s AND Payment_Status = 'Pending'",
               (total, order_id))
    return total


def add_order_item(order_id: int, product_id: int, quantity: int) -> int:
    """Add a product to an open order (or raise the quantity of its existing line)."""
    try:
        product_id = clean_int(product_id, minimum=1)
        quantity = clean_int(quantity, minimum=1, maximum=100_000)
    except ValueError as exc:
        raise ValidationError(f"Product and quantity must be valid ({exc}).") from None
    with transaction() as tx:
        warehouse_id = _open_order_context(tx, order_id)
        product = tx.query_one("SELECT Price FROM PRODUCT WHERE Product_ID = %s", (product_id,))
        if product is None:
            raise ValidationError("Product: the selected record does not exist.")
        existing = tx.query_one("SELECT Order_Item_ID, Quantity, Unit_Price FROM ORDER_ITEM "
                                "WHERE Order_ID = %s AND Product_ID = %s FOR UPDATE", (order_id, product_id))
        inventory_service.apply_delta(tx, warehouse_id, product_id, -quantity)
        if existing:
            new_qty = existing["Quantity"] + quantity
            tx.execute("UPDATE ORDER_ITEM SET Quantity = %s, Subtotal = %s WHERE Order_Item_ID = %s",
                       (new_qty, existing["Unit_Price"] * new_qty, existing["Order_Item_ID"]))
            item_id = existing["Order_Item_ID"]
        else:
            _, item_id = tx.execute(
                "INSERT INTO ORDER_ITEM (Order_ID, Product_ID, Quantity, Unit_Price, Subtotal) "
                "VALUES (%s, %s, %s, %s, %s)",
                (order_id, product_id, quantity, product["Price"], product["Price"] * quantity))
        _recalculate_total(tx, order_id)
        return item_id


def update_order_item(order_item_id: int, quantity: int) -> None:
    """Change the quantity of an item; stock moves only by the difference."""
    try:
        quantity = clean_int(quantity, minimum=1, maximum=100_000)
    except ValueError as exc:
        raise ValidationError(f"Quantity {exc}.") from None
    item = query_one("SELECT Order_ID FROM ORDER_ITEM WHERE Order_Item_ID = %s", (order_item_id,))
    if item is None:
        raise NotFoundError(f"Order item #{order_item_id} was not found.")
    with transaction() as tx:
        warehouse_id = _open_order_context(tx, item["Order_ID"])
        row = tx.query_one("SELECT Product_ID, Quantity, Unit_Price FROM ORDER_ITEM "
                           "WHERE Order_Item_ID = %s FOR UPDATE", (order_item_id,))
        if row is None:
            raise NotFoundError(f"Order item #{order_item_id} was not found.")
        inventory_service.apply_delta(tx, warehouse_id, row["Product_ID"], row["Quantity"] - quantity)
        tx.execute("UPDATE ORDER_ITEM SET Quantity = %s, Subtotal = %s WHERE Order_Item_ID = %s",
                   (quantity, row["Unit_Price"] * quantity, order_item_id))
        _recalculate_total(tx, item["Order_ID"])


def remove_order_item(order_item_id: int) -> None:
    """Remove an item from an open order and restore its stock. The last item cannot be removed."""
    item = query_one("SELECT Order_ID FROM ORDER_ITEM WHERE Order_Item_ID = %s", (order_item_id,))
    if item is None:
        raise NotFoundError(f"Order item #{order_item_id} was not found.")
    with transaction() as tx:
        warehouse_id = _open_order_context(tx, item["Order_ID"])
        row = tx.query_one("SELECT Product_ID, Quantity FROM ORDER_ITEM WHERE Order_Item_ID = %s FOR UPDATE",
                           (order_item_id,))
        if row is None:
            raise NotFoundError(f"Order item #{order_item_id} was not found.")
        count = tx.query_one("SELECT COUNT(*) AS n FROM ORDER_ITEM WHERE Order_ID = %s", (item["Order_ID"],))["n"]
        if count <= 1:
            raise BusinessRuleError("An order must keep at least one item. Cancel the order instead.")
        inventory_service.apply_delta(tx, warehouse_id, row["Product_ID"], row["Quantity"])
        tx.execute("DELETE FROM ORDER_ITEM WHERE Order_Item_ID = %s", (order_item_id,))
        _recalculate_total(tx, item["Order_ID"])


def list_order_items(order_id: int | None = None) -> list[dict[str, Any]]:
    sql = ("SELECT oi.Order_Item_ID AS ID, oi.Order_ID AS Order_ID, p.Product_Name AS Product, oi.Quantity, "
           "oi.Unit_Price, oi.Subtotal FROM ORDER_ITEM oi JOIN PRODUCT p ON p.Product_ID = oi.Product_ID")
    params: list[Any] = []
    if order_id:
        sql += " WHERE oi.Order_ID = %s"
        params.append(order_id)
    return query(sql + " ORDER BY oi.Order_ID DESC, oi.Order_Item_ID", params)
