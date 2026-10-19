"""SQL analytics: results must be real MySQL output matching the seed data."""
from decimal import Decimal

import pytest

from config.settings import DATABASE_DIR
from services import inventory_service, reporting_service as R


def test_aggregate_query_returns_real_mysql_values():
    row = R.run_lab_query("Q2")[0]
    assert row["total_orders"] == 7
    assert row["completed_payment_total"] == Decimal("35799.00")      # 4500+12000+6200+7399+5700
    assert row["average_product_price"] == Decimal("4199.88")
    assert row["total_units_in_stock"] == 929


def test_group_by_having_filters_groups():
    assert {r["Category_Name"] for r in R.run_lab_query("Q3", {"min_products": 2})} == {
        "Electronics", "Home Appliances", "Fitness", "Accessories"} - {"Accessories"}
    assert [r["Category_Name"] for r in R.run_lab_query("Q3", {"min_products": 3})] == ["Electronics"]


def test_multi_table_join_connects_customer_order_item_product():
    rows = R.run_lab_query("Q4")
    assert len(rows) == 10
    first = rows[0]
    assert (first["Order_ID"], first["customer"], first["product"], first["Quantity"]) == (
        1001, "Aarav Sharma", "Wireless Noise-Cancelling Headphones", 1)


def test_left_join_keeps_shipments_without_delivery():
    rows = R.run_lab_query("Q5")
    assert len(rows) == 4
    missing = [r for r in rows if r["Delivery_ID"] is None]
    assert [r["Shipment_ID"] for r in missing] == [3] and missing[0]["delivery_info"] == "No delivery record"


def test_subquery_above_average_price():
    names = {r["Product_Name"] for r in R.run_lab_query("Q6")}
    assert names == {"Smart Vacuum Cleaner", "Air Fryer 4L", "Wireless Noise-Cancelling Headphones"}


def test_subquery_products_in_warehouse():
    assert {r["Product_ID"] for r in R.run_lab_query("Q6b", {"warehouse_id": 3})} == {105, 107, 108}


def test_view_lists_only_active_shipments():
    rows = R.run_lab_query("Q7")
    assert {r["Tracking_Number"] for r in rows} == {"BD123456789", "DT556677", None}
    assert all(r["Shipment_Status"] != "Delivered" for r in rows)


def test_low_stock_query_only_qualifying_rows():
    rows = R.run_lab_query("Q8")
    assert {(r["Product_Name"], r["Warehouse_Name"]) for r in rows} == {
        ("Air Fryer 4L", "West Zone Hub"), ("Fitness Band", "North Zone Hub"), ("Yoga Mat", "West Zone Hub")}
    assert all(r["Quantity_Available"] < r["Reorder_Level"] for r in rows)
    assert len(inventory_service.low_stock()) == 3


def test_low_stock_boundary_equal_is_not_low():
    from services import entities as E
    E.inventory.update(6, {"Quantity_Available": "15", "Reorder_Level": "15"})   # exactly at the level
    assert "Air Fryer 4L" not in {r["Product"] for r in inventory_service.low_stock()}


def test_stock_update_changes_low_stock_report():
    inventory_service.adjust(6, set_to=100)
    assert len(inventory_service.low_stock()) == 2


def test_customer_history_is_parameterised():
    ids = [r["Order_ID"] for r in R.run_lab_query("Q9", {"customer_id": 1})]
    assert ids == [1007, 1001]
    assert R.run_lab_query("Q9", {"customer_id": 999}) == []


def test_payment_reports():
    assert len(R.run_lab_query("Q10")) == 7
    grouped = {(r["Payment_Method"], r["Payment_Status"]): r["total_amount"] for r in R.run_lab_query("Q10b")}
    assert grouped[("UPI", "Completed")] == Decimal("17599.00")


def test_missing_parameter_rejected():
    from database.errors import ValidationError
    with pytest.raises(ValidationError):
        R.run_lab_query("Q9", {})
    with pytest.raises(ValidationError):
        R.run_lab_query("Q99")


@pytest.mark.parametrize("q", R.LAB_QUERIES, ids=lambda q: q.id)
def test_every_lab_query_is_a_readonly_select_and_runs(q):
    first = q.sql.lstrip().upper()
    assert first.startswith("SELECT") and not any(
        w in q.sql.upper() for w in ("INSERT ", "UPDATE ", "DELETE ", "DROP ", "ALTER ", "TRUNCATE "))
    R.run_lab_query(q.id, {"customer_id": 1, "warehouse_id": 1})     # must not raise


def test_queries_sql_file_is_up_to_date():
    assert (DATABASE_DIR / "queries.sql").read_text(encoding="utf-8") == R.render_queries_sql()


def test_dashboard_metrics_reflect_changes():
    from services import entities as E
    before = R.dashboard_metrics()["Customers"]
    E.customers.create({"Name": "Dash", "Email": "dash@x.com"})
    assert R.dashboard_metrics()["Customers"] == before + 1
