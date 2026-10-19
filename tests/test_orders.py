"""Order workflow: placement, stock, search, lifecycle."""
from datetime import date
from decimal import Decimal

import pytest

from database.errors import BusinessRuleError, InsufficientStockError, NotFoundError, ValidationError
from services import order_service as O


def test_search_existing_order():
    rows, total = O.list_orders(search="1003")
    assert total == 1 and rows[0]["Order_ID"] == 1003 and rows[0]["Customer"] == "Karthik Raman"


def test_search_nonexistent_order_returns_empty():
    rows, total = O.list_orders(search="99999")
    assert rows == [] and total == 0


def test_search_by_status_and_date_filters():
    rows, _ = O.list_orders(status="Shipped")
    assert {r["Order_ID"] for r in rows} == {1002, 1005}
    rows, _ = O.list_orders(date_from=date(2026, 10, 14), date_to=date(2026, 10, 15))
    assert {r["Order_ID"] for r in rows} == {1006, 1007}


def test_place_valid_order_commits_everything(count, stock):
    before_stock = stock(1, 101)
    oid = O.place_order(2, [{"product_id": 101, "quantity": 2}, {"product_id": 106, "quantity": 1}], 1,
                        payment_method="UPI", payment_status="Completed")
    d = O.get_order_details(oid)
    assert d["order"]["Order_Status"] == "Processing"
    assert d["order"]["Total_Amount"] == Decimal("10200.00")          # 2*4500 + 1200
    assert len(d["items"]) == 2 and d["total_matches"]
    assert d["payment"]["Payment_Status"] == "Completed" and d["payment"]["Amount"] == Decimal("10200.00")
    assert len(d["shipments"]) == 1 and d["shipments"][0]["Shipment_Status"] == "Packed"
    assert d["shipments"][0]["Warehouse_ID"] == 1
    assert stock(1, 101) == before_stock - 2                          # deducted once


def test_place_order_without_payment_is_placed_status():
    oid = O.place_order(1, [{"product_id": 103, "quantity": 1}], 1)
    d = O.get_order_details(oid)
    assert d["order"]["Order_Status"] == "Placed" and d["payment"] is None


def test_duplicate_product_lines_are_merged(stock):
    before = stock(1, 103)
    oid = O.place_order(1, [{"product_id": 103, "quantity": 1}, {"product_id": 103, "quantity": 2}], 1)
    d = O.get_order_details(oid)
    assert len(d["items"]) == 1 and d["items"][0]["Quantity"] == 3 and stock(1, 103) == before - 3


def test_insufficient_stock_fails_with_no_partial_writes(snapshot):
    before = snapshot()
    with pytest.raises(InsufficientStockError, match="only 8 available"):
        O.place_order(1, [{"product_id": 101, "quantity": 1}, {"product_id": 104, "quantity": 9}], 2,
                      payment_method="UPI", payment_status="Completed")
    assert snapshot() == before


def test_product_not_stocked_in_warehouse_rejected(snapshot):
    before = snapshot()
    with pytest.raises(InsufficientStockError, match="not stocked"):
        O.place_order(1, [{"product_id": 108, "quantity": 1}], 1)     # product 108 only in warehouse 3
    assert snapshot() == before


@pytest.mark.parametrize("items", [[{"product_id": 101, "quantity": 0}], [{"product_id": 101, "quantity": -2}],
                                   [{"product_id": 101, "quantity": "x"}], [{"product_id": 9999, "quantity": 1}]])
def test_invalid_items_rejected(items, snapshot):
    before = snapshot()
    with pytest.raises((ValidationError, InsufficientStockError)):
        O.place_order(1, items, 1)
    assert snapshot() == before


def test_unknown_customer_rejected(snapshot):
    before = snapshot()
    with pytest.raises(ValidationError, match="Customer"):
        O.place_order(999, [{"product_id": 101, "quantity": 1}], 1)
    assert snapshot() == before


def test_availability_check_report():
    rows = O.check_availability([{"product_id": 104, "quantity": 9}, {"product_id": 101, "quantity": 1}], 2)
    by = {r["Product_ID"]: r for r in rows}
    assert by[104]["OK"] is False and by[104]["Available"] == 8 and by[101]["OK"] is True


# ------------------------------------------------------------------ lifecycle
def test_cancel_restores_stock_exactly_once(stock):
    start = stock(1, 103)
    oid = O.place_order(1, [{"product_id": 103, "quantity": 4}], 1, payment_method="UPI", payment_status="Completed")
    assert stock(1, 103) == start - 4
    O.cancel_order(oid)
    assert stock(1, 103) == start
    d = O.get_order_details(oid)
    assert d["order"]["Order_Status"] == "Cancelled" and d["payment"]["Payment_Status"] == "Refunded"
    assert d["shipments"][0]["Shipment_Status"] == "Cancelled"
    with pytest.raises(BusinessRuleError, match="can no longer be cancelled"):
        O.cancel_order(oid)                                          # second cancel must not restore again
    assert stock(1, 103) == start


def test_cannot_cancel_shipped_order():
    with pytest.raises(BusinessRuleError):
        O.cancel_order(1002)


def test_edit_item_quantity_moves_only_the_difference(stock):
    start = stock(1, 103)
    oid = O.place_order(1, [{"product_id": 103, "quantity": 2}], 1)
    item = O.get_order_details(oid)["items"][0]["Order_Item_ID"]
    O.update_order_item(item, 5)
    assert stock(1, 103) == start - 5
    O.update_order_item(item, 1)
    assert stock(1, 103) == start - 1
    assert O.get_order_details(oid)["order"]["Total_Amount"] == Decimal("2500.00")
    O.update_order_item(item, 1)                                      # retry with same value: no change
    assert stock(1, 103) == start - 1


def test_edit_item_beyond_stock_rejected_and_unchanged(stock):
    oid = O.place_order(1, [{"product_id": 103, "quantity": 2}], 1)
    item = O.get_order_details(oid)["items"][0]["Order_Item_ID"]
    left = stock(1, 103)
    with pytest.raises(InsufficientStockError):
        O.update_order_item(item, 9999)
    assert stock(1, 103) == left and O.get_order_details(oid)["items"][0]["Quantity"] == 2


def test_add_and_remove_item_keep_totals_and_stock_consistent(stock):
    start106 = stock(1, 106)
    oid = O.place_order(1, [{"product_id": 103, "quantity": 1}], 1)
    new_item = O.add_order_item(oid, 106, 2)
    assert stock(1, 106) == start106 - 2
    assert O.get_order_details(oid)["order"]["Total_Amount"] == Decimal("4900.00")
    O.remove_order_item(new_item)
    assert stock(1, 106) == start106
    with pytest.raises(BusinessRuleError, match="at least one item"):
        O.remove_order_item(O.get_order_details(oid)["items"][0]["Order_Item_ID"])


def test_paid_order_items_are_locked():
    oid = O.place_order(1, [{"product_id": 103, "quantity": 1}], 1, payment_method="UPI", payment_status="Completed")
    item = O.get_order_details(oid)["items"][0]["Order_Item_ID"]
    with pytest.raises(BusinessRuleError, match="locked"):
        O.update_order_item(item, 2)


def test_only_cancelled_orders_can_be_deleted(count):
    oid = O.place_order(1, [{"product_id": 103, "quantity": 1}], 1, payment_method="UPI", payment_status="Pending")
    with pytest.raises(BusinessRuleError, match="Only cancelled"):
        O.delete_order(oid)
    O.cancel_order(oid)
    O.delete_order(oid)
    assert count("ORDERS", "Order_ID = %s", (oid,)) == 0
    assert count("ORDER_ITEM", "Order_ID = %s", (oid,)) == 0 and count("PAYMENT", "Order_ID = %s", (oid,)) == 0
    with pytest.raises(NotFoundError):
        O.get_order_details(oid)


def test_extra_shipment_never_deducts_stock_again(stock):
    from services import shipment_service as S
    oid = O.place_order(1, [{"product_id": 103, "quantity": 3}], 1)
    after_order = stock(1, 103)
    S.create_shipment(oid, 1)                                         # second (split) shipment
    assert stock(1, 103) == after_order
