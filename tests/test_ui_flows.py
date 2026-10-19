"""Headless UI tests (Streamlit AppTest): real clicks, real MySQL (isolated test database)."""
import re
from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

from database.connection import query, scalar

APP = str(Path(__file__).resolve().parent.parent / "app.py")
NAV = re.findall(r'^\s+\("([^"]+)", "(\w+)"\)', Path(APP).read_text(encoding="utf-8"), re.M)


def open_page(label: str) -> AppTest:
    at = AppTest.from_file(APP, default_timeout=60).run()
    at.sidebar.radio(key="nav").set_value(label).run()
    return at


def button(at, label):
    return next(b for b in at.button if b.label == label)


def text(msgs):
    return " | ".join(m.value for m in msgs)


def test_navigation_has_the_thirteen_required_sections():
    assert [n for n, _ in NAV] == [
        "Dashboard", "Customers", "Products & Categories", "Sellers & Suppliers", "Warehouses & Inventory",
        "Orders & Order Items", "Payments", "Shipments & Deliveries", "Returns & Refunds", "Product Reviews",
        "Search & Tracking", "SQL Analytics Lab", "Database Information"]


@pytest.mark.parametrize("label", [n for n, _ in NAV])
def test_every_page_renders_without_error(label):
    at = open_page(label)
    assert not at.exception, [e.value for e in at.exception]
    assert not at.error, text(at.error)


def test_dashboard_shows_live_numbers(count):
    at = open_page("Dashboard")
    metrics = {m.label: m.value for m in at.metric}
    assert metrics["Customers"] == str(count("CUSTOMER")) and metrics["Orders"] == "7"
    assert metrics["Low-stock items"] == "3"


def test_add_customer_through_the_form_writes_to_mysql(count):
    at = open_page("Customers")
    at.text_input(key="cust_add_Name_0").set_value("UI Test Customer")
    at.text_input(key="cust_add_Email_0").set_value("ui.test@email.com")
    at.text_input(key="cust_add_Phone_0").set_value("9000011111")
    button(at, "Add customer").click().run()
    assert not at.exception
    assert count("CUSTOMER", "Email = %s", ("ui.test@email.com",)) == 1
    assert "was added" in text(at.success)


def test_form_shows_validation_and_duplicate_errors(count):
    before = count("CUSTOMER")
    at = open_page("Customers")
    button(at, "Add customer").click().run()                       # empty form
    assert "Name is required" in text(at.error)
    at.text_input(key="cust_add_Name_0").set_value("Dup")
    at.text_input(key="cust_add_Email_0").set_value("aarav@email.com")
    button(at, "Add customer").click().run()
    assert "already in use" in text(at.error)
    assert count("CUSTOMER") == before


def test_negative_product_price_shows_message(count):
    before = count("PRODUCT")
    at = open_page("Products & Categories")
    at.text_input(key="prod_add_Product_Name_0").set_value("Bad Price")
    at.text_input(key="prod_add_Price_0").set_value("-10")
    button(at, "Add product").click().run()
    assert "greater than 0" in text(at.error) and count("PRODUCT") == before


def test_delete_referenced_customer_is_blocked_in_ui(count):
    at = open_page("Customers")
    at.selectbox(key="cust_del_pick").set_value(1)
    at.run()
    at.checkbox(key="cust_del_1_confirm").check().run()
    button(at, "Delete customer #1").click().run()
    assert "still refer" in text(at.error)
    assert count("CUSTOMER", "Customer_ID = 1") == 1


def test_delete_button_disabled_until_confirmed():
    at = open_page("Customers")
    at.selectbox(key="cust_del_pick").set_value(1).run()
    assert button(at, "Delete customer #1").disabled is True


def test_place_order_through_the_workflow(count, stock):
    start = stock(1, 103)
    at = open_page("Orders & Order Items")
    at.selectbox(key="no_customer").set_value(2)
    at.selectbox(key="no_warehouse").set_value(1)
    at.selectbox(key="no_product").set_value(103).run()
    at.number_input(key="no_qty").set_value(2)
    button(at, "Add to order").click().run()
    assert "Order total: INR 5,000.00" in text(at.markdown)
    at.selectbox(key="no_method").set_value("UPI").run()
    at.selectbox(key="no_pstatus").set_value("Completed").run()
    button(at, "Place order").click().run()
    assert not at.exception and not at.error, text(at.error)
    assert count("ORDERS") == 8 and "was placed" in text(at.success)
    new = query("SELECT * FROM ORDERS ORDER BY Order_ID DESC LIMIT 1")[0]
    assert new["Customer_ID"] == 2 and str(new["Total_Amount"]) == "5000.00" and new["Order_Status"] == "Processing"
    assert stock(1, 103) == start - 2
    assert count("PAYMENT", "Order_ID = %s", (new["Order_ID"],)) == 1
    assert count("SHIPMENT", "Order_ID = %s", (new["Order_ID"],)) == 1


def test_place_order_button_blocked_when_stock_is_short(count):
    at = open_page("Orders & Order Items")
    at.selectbox(key="no_warehouse").set_value(2)
    at.selectbox(key="no_product").set_value(104).run()
    at.number_input(key="no_qty").set_value(9)
    button(at, "Add to order").click().run()
    assert "exceed the stock" in text(at.error)
    assert button(at, "Place order").disabled is True
    assert count("ORDERS") == 7


def test_sql_lab_runs_query_on_mysql():
    at = open_page("SQL Analytics Lab")
    at.selectbox(key="lab_query").set_value("Q8").run()
    button(at, "Run query").click().run()
    assert not at.exception and not at.error
    assert "3 row(s)" in text(at.markdown)
    assert any("SELECT" in c.value for c in at.code)
    assert len(at.dataframe) == 1


def test_sql_lab_parameter_changes_result():
    at = open_page("SQL Analytics Lab")
    at.selectbox(key="lab_query").set_value("Q3").run()
    at.number_input(key="lab_Q3_min_products").set_value(3)
    button(at, "Run query").click().run()
    assert "1 row(s)" in text(at.markdown)


def test_search_for_missing_order_shows_empty_state():
    at = open_page("Orders & Order Items")
    at.text_input(key="ob_q").set_value("99999").run()
    assert any("No orders match your search" in i.value for i in at.info)


def test_track_shipment_by_tracking_number():
    at = open_page("Search & Tracking")
    at.text_input(key="trk_q").set_value("BD123456789").run()
    assert "Priya Singh" in text(at.markdown)
    at.text_input(key="trk_q").set_value("NOPE").run()
    assert any("No shipment has the tracking number" in w.value for w in at.warning)


def test_app_with_bad_credentials_shows_clear_message(monkeypatch):
    monkeypatch.setenv("DB_PASSWORD", "wrong-password-123")
    at = AppTest.from_file(APP, default_timeout=60).run()
    assert not at.exception
    msg = text(at.error)
    assert "cannot connect" in msg and "password" in msg.lower() and "wrong-password-123" not in msg


def test_app_with_server_down_shows_clear_message(monkeypatch):
    monkeypatch.setenv("DB_PORT", "3999")
    at = AppTest.from_file(APP, default_timeout=60).run()
    assert "Cannot reach MySQL" in text(at.error)


def test_stock_adjust_updates_low_stock_dashboard():
    at = open_page("Warehouses & Inventory")
    at.selectbox(key="inv_adj_pick").set_value(6).run()
    form_input = [n for n in at.number_input if n.label == "New quantity"][0]
    form_input.set_value(100)
    button(at, "Apply stock change").click().run()
    assert "quantity is now 100" in text(at.success)
    assert scalar("SELECT Quantity_Available FROM INVENTORY WHERE Inventory_ID = 6") == 100
    assert {m.label: m.value for m in open_page("Dashboard").metric}["Low-stock items"] == "2"
