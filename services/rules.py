"""Business-rule validators for the extension tables (returns, refunds, reviews).

Each function receives the merged record (existing values overlaid with the
cleaned new values) and the existing record (``None`` when creating) and
raises :class:`~database.errors.ValidationError` or
:class:`~database.errors.BusinessRuleError` when a rule is broken.
"""
from __future__ import annotations

from decimal import Decimal
from typing import Any

from database.connection import query_one, scalar
from database.errors import BusinessRuleError, ValidationError


def validate_return(merged: dict[str, Any], existing: dict[str, Any] | None) -> None:
    item = query_one(
        "SELECT oi.Order_Item_ID, oi.Quantity, oi.Order_ID, o.Order_Status, o.Order_Date "
        "FROM ORDER_ITEM oi JOIN ORDERS o ON o.Order_ID = oi.Order_ID WHERE oi.Order_Item_ID = %s",
        (merged["Order_Item_ID"],),
    )
    if item is None:
        raise ValidationError("Order item: the selected record does not exist.")
    if item["Order_Status"] != "Delivered":
        raise BusinessRuleError(
            f"Only items of delivered orders can be returned (order {item['Order_ID']} is "
            f"'{item['Order_Status']}').")
    already = scalar(
        "SELECT COALESCE(SUM(Quantity), 0) FROM RETURNS "
        "WHERE Order_Item_ID = %s AND Return_Status <> 'Rejected' AND Return_ID <> %s",
        (merged["Order_Item_ID"], existing["Return_ID"] if existing else 0),
    )
    remaining = item["Quantity"] - int(already)
    if merged["Quantity"] > remaining:
        raise ValidationError(
            f"Return quantity {merged['Quantity']} is more than the {remaining} unit(s) of this "
            f"order item that can still be returned (ordered {item['Quantity']}, already returned {int(already)}).")
    if merged["Return_Date"] < item["Order_Date"]:
        raise ValidationError("Return date cannot be earlier than the order date.")


def validate_refund(merged: dict[str, Any], existing: dict[str, Any] | None) -> None:
    ret = query_one(
        "SELECT r.Return_ID, r.Quantity, r.Return_Status, oi.Unit_Price "
        "FROM RETURNS r JOIN ORDER_ITEM oi ON oi.Order_Item_ID = r.Order_Item_ID WHERE r.Return_ID = %s",
        (merged["Return_ID"],),
    )
    if ret is None:
        raise ValidationError("Return: the selected record does not exist.")
    if ret["Return_Status"] not in ("Approved", "Completed"):
        raise BusinessRuleError(
            f"A refund needs an Approved or Completed return (this return is '{ret['Return_Status']}').")
    maximum = Decimal(ret["Quantity"]) * ret["Unit_Price"]
    if merged["Amount"] > maximum:
        raise ValidationError(
            f"Refund amount {merged['Amount']} exceeds the value of the returned goods ({maximum}).")


def validate_review(merged: dict[str, Any], existing: dict[str, Any] | None) -> None:
    bought = query_one(
        "SELECT 1 AS x FROM ORDER_ITEM oi JOIN ORDERS o ON o.Order_ID = oi.Order_ID "
        "WHERE o.Customer_ID = %s AND oi.Product_ID = %s AND o.Order_Status <> 'Cancelled'",
        (merged["Customer_ID"], merged["Product_ID"]),
    )
    if bought is None:
        raise BusinessRuleError("A review is only accepted from a customer who ordered this product "
                                "(verified purchase).")
