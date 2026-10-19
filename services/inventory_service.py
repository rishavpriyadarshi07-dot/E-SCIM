"""Inventory / stock operations.

The functions that take a ``tx`` run INSIDE the caller's transaction, so stock
changes commit or roll back together with the order they belong to.
Every stock row is read with ``SELECT ... FOR UPDATE`` (row lock) before it
is changed, which makes "check stock, then deduct" atomic even if two users
order the same product at the same moment. Locks are always taken in
``Inventory_ID`` order to avoid deadlocks.
"""
from __future__ import annotations

from typing import Any

from database.connection import Tx, query, transaction
from database.errors import BusinessRuleError, InsufficientStockError, NotFoundError
from services.validators import clean_int


def order_quantities(tx: Tx, order_id: int) -> dict[int, int]:
    """Product -> total quantity of an order's items."""
    rows = tx.query("SELECT Product_ID, SUM(Quantity) AS q FROM ORDER_ITEM WHERE Order_ID = %s "
                    "GROUP BY Product_ID", (order_id,))
    return {r["Product_ID"]: int(r["q"]) for r in rows}


def _lock_rows(tx: Tx, warehouse_id: int, product_ids: list[int]) -> dict[int, dict[str, Any]]:
    if not product_ids:
        return {}
    marks = ", ".join(["%s"] * len(product_ids))
    rows = tx.query(
        "SELECT Inventory_ID, Product_ID, Quantity_Available FROM INVENTORY "
        f"WHERE Warehouse_ID = %s AND Product_ID IN ({marks}) ORDER BY Inventory_ID FOR UPDATE",
        [warehouse_id, *product_ids],
    )
    return {r["Product_ID"]: r for r in rows}


def ensure_stock(tx: Tx, warehouse_id: int, wanted: dict[int, int]) -> dict[int, dict[str, Any]]:
    """Lock the stock rows and raise :class:`InsufficientStockError` listing every shortage."""
    rows = _lock_rows(tx, warehouse_id, list(wanted))
    names = {r["Product_ID"]: r["Product_Name"] for r in tx.query(
        f"SELECT Product_ID, Product_Name FROM PRODUCT WHERE Product_ID IN ({', '.join(['%s'] * len(wanted))})",
        list(wanted))} if wanted else {}
    problems = []
    for product_id, qty in wanted.items():
        label = names.get(product_id, f"product {product_id}")
        row = rows.get(product_id)
        if row is None:
            problems.append(f"{label}: not stocked in this warehouse")
        elif row["Quantity_Available"] < qty:
            problems.append(f"{label}: requested {qty}, only {row['Quantity_Available']} available")
    if problems:
        raise InsufficientStockError("Insufficient stock - " + "; ".join(problems) + ".")
    return rows


def deduct_items(tx: Tx, warehouse_id: int, wanted: dict[int, int]) -> None:
    """Subtract ``wanted`` quantities from one warehouse (all-or-nothing within ``tx``)."""
    rows = ensure_stock(tx, warehouse_id, wanted)
    for product_id, qty in wanted.items():
        # The extra "AND Quantity_Available >= %s" is a second, database-level guard.
        affected, _ = tx.execute(
            "UPDATE INVENTORY SET Quantity_Available = Quantity_Available - %s, Last_Updated = CURDATE() "
            "WHERE Inventory_ID = %s AND Quantity_Available >= %s",
            (qty, rows[product_id]["Inventory_ID"], qty),
        )
        if affected != 1:  # pragma: no cover - only if the guard above is bypassed
            raise InsufficientStockError("Stock changed while the order was being placed. Please retry.")


def restore_items(tx: Tx, warehouse_id: int, wanted: dict[int, int]) -> None:
    """Add quantities back (used when an order is cancelled or an item is reduced)."""
    rows = _lock_rows(tx, warehouse_id, list(wanted))
    for product_id, qty in wanted.items():
        row = rows.get(product_id)
        if row is None:
            raise BusinessRuleError(
                f"Cannot restore stock: product {product_id} has no inventory record in warehouse "
                f"{warehouse_id} any more.")
        tx.execute("UPDATE INVENTORY SET Quantity_Available = Quantity_Available + %s, "
                   "Last_Updated = CURDATE() WHERE Inventory_ID = %s", (qty, row["Inventory_ID"]))


def apply_delta(tx: Tx, warehouse_id: int | None, product_id: int, delta: int) -> None:
    """Change stock by ``delta`` (negative = take from stock). No-op when no warehouse is allocated."""
    if warehouse_id is None or delta == 0:
        return
    if delta < 0:
        deduct_items(tx, warehouse_id, {product_id: -delta})
    else:
        restore_items(tx, warehouse_id, {product_id: delta})


# ---------------------------------------------------------------- stand-alone operations
def adjust(inventory_id: int, *, set_to: int | None = None, delta: int | None = None) -> int:
    """Set or change the quantity of one inventory record; returns the new quantity.

    Exactly one of ``set_to`` / ``delta`` must be given. The result may not be
    negative. Runs in a transaction with a row lock.
    """
    if (set_to is None) == (delta is None):
        raise BusinessRuleError("Give either a new quantity or a change, not both.")
    with transaction() as tx:
        row = tx.query_one("SELECT Inventory_ID, Quantity_Available FROM INVENTORY "
                           "WHERE Inventory_ID = %s FOR UPDATE", (inventory_id,))
        if row is None:
            raise NotFoundError(f"Inventory record #{inventory_id} was not found.")
        if set_to is not None:
            new_qty = clean_int_field("New quantity", set_to, minimum=0)
        else:
            change = clean_int_field("Change", delta, minimum=-2_000_000_000)
            new_qty = row["Quantity_Available"] + change
            if new_qty < 0:
                raise BusinessRuleError(
                    f"Stock cannot go below zero (current {row['Quantity_Available']}, change {change}).")
        tx.execute("UPDATE INVENTORY SET Quantity_Available = %s, Last_Updated = CURDATE() "
                   "WHERE Inventory_ID = %s", (new_qty, inventory_id))
        return new_qty


def clean_int_field(label: str, value: Any, *, minimum: int) -> int:
    from database.errors import ValidationError
    try:
        return clean_int(value, minimum=minimum)
    except ValueError as exc:
        raise ValidationError(f"{label} {exc}.") from None


def low_stock(warehouse_id: int | None = None, limit: int = 200) -> list[dict[str, Any]]:
    """Inventory rows whose quantity is below their reorder level (most urgent first)."""
    where, params = "WHERE i.Quantity_Available < i.Reorder_Level", []
    if warehouse_id:
        where += " AND i.Warehouse_ID = %s"
        params.append(warehouse_id)
    return query(
        "SELECT i.Inventory_ID AS Inventory_ID, p.Product_Name AS Product, w.Warehouse_Name AS Warehouse, "
        "i.Quantity_Available AS Quantity, i.Reorder_Level AS Reorder_Level, "
        "(i.Reorder_Level - i.Quantity_Available) AS Shortfall, i.Last_Updated AS Last_Updated "
        "FROM INVENTORY i JOIN PRODUCT p ON p.Product_ID = i.Product_ID "
        "JOIN WAREHOUSE w ON w.Warehouse_ID = i.Warehouse_ID "
        f"{where} ORDER BY Shortfall DESC, Product LIMIT %s",
        [*params, int(limit)],
    )


def stock_by_warehouse() -> list[dict[str, Any]]:
    return query(
        "SELECT w.Warehouse_Name AS Warehouse, COALESCE(SUM(i.Quantity_Available), 0) AS Units "
        "FROM WAREHOUSE w LEFT JOIN INVENTORY i ON i.Warehouse_ID = w.Warehouse_ID "
        "GROUP BY w.Warehouse_ID, w.Warehouse_Name ORDER BY w.Warehouse_Name")


def availability(product_ids: list[int], warehouse_id: int) -> dict[int, int]:
    """Quantity on hand per product in one warehouse (0 when not stocked)."""
    if not product_ids:
        return {}
    marks = ", ".join(["%s"] * len(product_ids))
    rows = query(f"SELECT Product_ID, Quantity_Available FROM INVENTORY "
                 f"WHERE Warehouse_ID = %s AND Product_ID IN ({marks})", [warehouse_id, *product_ids])
    found = {r["Product_ID"]: int(r["Quantity_Available"]) for r in rows}
    return {pid: found.get(pid, 0) for pid in product_ids}
