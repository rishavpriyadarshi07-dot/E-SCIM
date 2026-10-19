"""Search queries that need joins beyond the generic listings.

Every statement is parameterised; ``LIKE`` patterns are escaped so that the
characters ``%`` and ``_`` typed by a user are matched literally.
"""
from __future__ import annotations

from decimal import Decimal
from typing import Any

from database.connection import query
from database.errors import ValidationError
from services.base import _like_term
from services.validators import clean_decimal


def search_products(text: str = "", category_id: int | None = None, supplier_id: int | None = None,
                    min_price: Any = None, max_price: Any = None, limit: int = 100) -> list[dict[str, Any]]:
    """Products by name/description, category, supplier and price range."""
    where, params = [], []
    if text and text.strip():
        term = _like_term(text.strip())
        where.append("(p.Product_Name LIKE %s OR p.Description LIKE %s OR CAST(p.Product_ID AS CHAR) LIKE %s)")
        params.extend([term] * 3)
    if category_id:
        where.append("p.Category_ID = %s")
        params.append(int(category_id))
    if supplier_id:
        where.append("EXISTS (SELECT 1 FROM SUPPLIER_PRODUCT sp WHERE sp.Product_ID = p.Product_ID AND sp.Supplier_ID = %s)")
        params.append(int(supplier_id))
    lo = hi = None
    try:
        if min_price not in (None, ""):
            lo = clean_decimal(min_price, minimum=Decimal("0"))
            where.append("p.Price >= %s")
            params.append(lo)
        if max_price not in (None, ""):
            hi = clean_decimal(max_price, minimum=Decimal("0"))
            where.append("p.Price <= %s")
            params.append(hi)
    except ValueError as exc:
        raise ValidationError(f"Price range {exc}.") from None
    if lo is not None and hi is not None and lo > hi:
        raise ValidationError("Minimum price cannot be higher than maximum price.")
    where_sql = (" WHERE " + " AND ".join(where)) if where else ""
    return query(
        "SELECT p.Product_ID AS ID, p.Product_Name AS Product, p.Price AS Price, c.Category_Name AS Category, "
        "s.Seller_Name AS Seller, "
        "(SELECT GROUP_CONCAT(su.Supplier_Name ORDER BY su.Supplier_Name SEPARATOR ', ') FROM SUPPLIER_PRODUCT sp "
        " JOIN SUPPLIER su ON su.Supplier_ID = sp.Supplier_ID WHERE sp.Product_ID = p.Product_ID) AS Suppliers, "
        "(SELECT COALESCE(SUM(i.Quantity_Available), 0) FROM INVENTORY i WHERE i.Product_ID = p.Product_ID) AS Total_Stock "
        "FROM PRODUCT p LEFT JOIN CATEGORY c ON c.Category_ID = p.Category_ID LEFT JOIN SELLER s ON s.Seller_ID = p.Seller_ID"
        f"{where_sql} ORDER BY p.Product_Name LIMIT %s", [*params, max(1, min(int(limit), 500))])


def search_inventory(text: str = "", warehouse_id: int | None = None, product_id: int | None = None,
                     low_only: bool = False, limit: int = 200) -> list[dict[str, Any]]:
    where, params = [], []
    if text and text.strip():
        term = _like_term(text.strip())
        where.append("(p.Product_Name LIKE %s OR w.Warehouse_Name LIKE %s OR w.Location LIKE %s)")
        params.extend([term] * 3)
    if warehouse_id:
        where.append("i.Warehouse_ID = %s")
        params.append(int(warehouse_id))
    if product_id:
        where.append("i.Product_ID = %s")
        params.append(int(product_id))
    if low_only:
        where.append("i.Quantity_Available < i.Reorder_Level")
    where_sql = (" WHERE " + " AND ".join(where)) if where else ""
    return query(
        "SELECT i.Inventory_ID AS ID, p.Product_Name AS Product, w.Warehouse_Name AS Warehouse, w.Location AS Location, "
        "i.Quantity_Available AS Quantity, i.Reorder_Level AS Reorder_Level, "
        "CASE WHEN i.Quantity_Available < i.Reorder_Level THEN 'LOW' ELSE 'OK' END AS Stock_Status, "
        "i.Last_Updated AS Last_Updated FROM INVENTORY i JOIN PRODUCT p ON p.Product_ID = i.Product_ID "
        f"JOIN WAREHOUSE w ON w.Warehouse_ID = i.Warehouse_ID{where_sql} ORDER BY p.Product_Name, w.Warehouse_Name LIMIT %s",
        [*params, max(1, min(int(limit), 500))])


def track_shipment(tracking_number: str) -> dict[str, Any] | None:
    """Everything connected to a tracking number (shipment, order, customer, warehouse, delivery, items)."""
    tracking_number = (tracking_number or "").strip()
    if not tracking_number:
        raise ValidationError("Enter a tracking number.")
    rows = query(
        "SELECT s.Shipment_ID, s.Tracking_Number, s.Carrier, s.Shipment_Status, s.Shipment_Date, "
        "w.Warehouse_Name, w.Location AS Warehouse_Location, o.Order_ID, o.Order_Status, o.Total_Amount, "
        "c.Name AS Customer_Name, c.Phone AS Customer_Phone, d.Delivery_ID, d.Delivery_Status, "
        "d.Delivery_Date, d.Delivery_Address "
        "FROM SHIPMENT s JOIN ORDERS o ON o.Order_ID = s.Order_ID JOIN CUSTOMER c ON c.Customer_ID = o.Customer_ID "
        "JOIN WAREHOUSE w ON w.Warehouse_ID = s.Warehouse_ID LEFT JOIN DELIVERY d ON d.Shipment_ID = s.Shipment_ID "
        "WHERE s.Tracking_Number = %s", (tracking_number,))
    if not rows:
        return None
    info = rows[0]
    info["items"] = query(
        "SELECT p.Product_Name AS Product, oi.Quantity, oi.Subtotal FROM ORDER_ITEM oi "
        "JOIN PRODUCT p ON p.Product_ID = oi.Product_ID WHERE oi.Order_ID = %s ORDER BY oi.Order_Item_ID",
        (info["Order_ID"],))
    return info


def product_ratings() -> list[dict[str, Any]]:
    return query(
        "SELECT p.Product_Name AS Product, COUNT(r.Review_ID) AS Reviews, ROUND(AVG(r.Rating), 2) AS Average_Rating "
        "FROM PRODUCT p JOIN REVIEW r ON r.Product_ID = p.Product_ID GROUP BY p.Product_ID, p.Product_Name "
        "ORDER BY Average_Rating DESC, Reviews DESC")


def active_shipment_view() -> list[dict[str, Any]]:
    return query("SELECT Tracking_Number, Carrier, Shipment_Status, Delivery_Status, Delivery_Address "
                 "FROM Active_Shipment_Tracking ORDER BY Shipment_Status, Tracking_Number")


def product_prices(product_ids: list[int]) -> dict[int, Decimal]:
    if not product_ids:
        return {}
    marks = ", ".join(["%s"] * len(product_ids))
    return {r["Product_ID"]: r["Price"] for r in query(
        f"SELECT Product_ID, Price FROM PRODUCT WHERE Product_ID IN ({marks})", product_ids)}


