"""CRUD against real MySQL (isolated test database)."""
import pytest

from database.connection import execute
from database.errors import BusinessRuleError, IntegrityViolation, NotFoundError
from services import entities as E
from services import order_service, payment_service, shipment_service


def test_add_valid_customer_is_inserted(count):
    before = count("CUSTOMER")
    new_id = E.customers.create({"Name": "Test User", "Email": "test.user@email.com",
                                 "Phone": "9000000001", "Address": "Somewhere"})
    assert count("CUSTOMER") == before + 1
    row = E.customers.get(new_id)
    assert row["Name"] == "Test User" and row["Email"] == "test.user@email.com"


def test_add_valid_product_appears_in_retrieval():
    new_id = E.products.create({"Product_Name": "Test Gadget", "Description": "d", "Price": "799.50",
                                "Category_ID": 1, "Seller_ID": 1})
    rows, total = E.products.list_records(search="Test Gadget")
    assert total == 1 and rows[0]["ID"] == new_id and str(rows[0]["Price"]) == "799.50"


def test_update_product_persists():
    E.products.update(101, {"Product_Name": "Headphones v2", "Price": "4999.00", "Category_ID": 1, "Seller_ID": 1})
    row = E.products.get(101)
    assert row["Product_Name"] == "Headphones v2" and str(row["Price"]) == "4999.00"


def test_update_to_someone_elses_email_rejected():
    from database.errors import ValidationError
    with pytest.raises(ValidationError, match="already in use"):
        E.customers.update(2, {"Name": "Priya Singh", "Email": "aarav@email.com"})


def test_delete_independent_record(count):
    new_id = E.customers.create({"Name": "Temp", "Email": "temp@email.com"})
    E.customers.delete(new_id)
    assert count("CUSTOMER", "Customer_ID = %s", (new_id,)) == 0


def test_delete_referenced_parent_is_rejected(count):
    before = count("CUSTOMER")
    with pytest.raises(IntegrityViolation, match="still refer"):
        E.customers.delete(1)                      # has orders
    with pytest.raises(IntegrityViolation):
        E.sellers.delete(1)                        # has products
    with pytest.raises(IntegrityViolation):
        E.warehouses.delete(1)                     # has stock + shipments
    assert count("CUSTOMER") == before


def test_database_itself_rejects_parent_delete():
    """Even bypassing the friendly pre-check, MySQL's foreign key refuses."""
    with pytest.raises(IntegrityViolation):
        execute("DELETE FROM CUSTOMER WHERE Customer_ID = %s", (1,))


def test_database_check_constraint_is_enforced():
    with pytest.raises(IntegrityViolation):
        execute("INSERT INTO ORDERS (Customer_ID, Order_Date, Order_Status, Total_Amount) "
                "VALUES (1, '2026-10-01', 'Bogus', 10)")


def test_hostile_search_text_is_harmless(count):
    before = count("CUSTOMER")
    rows, total = E.customers.list_records(search="x'; DROP TABLE CUSTOMER; --")
    assert total == 0 and rows == [] and count("CUSTOMER") == before


def test_wildcard_characters_are_escaped():
    rows, total = E.customers.list_records(search="%")
    assert total == 0


def test_get_missing_record():
    with pytest.raises(NotFoundError):
        E.customers.get(99999)


def test_supplier_warehouse_inventory_crud():
    s = E.suppliers.create({"Supplier_Name": "Acme", "Email": "acme@sup.com"})
    w = E.warehouses.create({"Warehouse_Name": "East Hub", "Location": "Kolkata", "Capacity": "1000"})
    i = E.inventory.create({"Warehouse_ID": w, "Product_ID": 101, "Quantity_Available": "50", "Reorder_Level": "10"})
    assert E.inventory.get(i)["Quantity_Available"] == 50
    E.inventory.update(i, {"Quantity_Available": "5", "Reorder_Level": "10"})
    assert E.inventory.get(i)["Quantity_Available"] == 5
    E.inventory.delete(i); E.warehouses.delete(w); E.suppliers.delete(s)


def test_negative_stock_rejected():
    from database.errors import ValidationError
    with pytest.raises(ValidationError):
        E.inventory.update(1, {"Quantity_Available": "-1", "Reorder_Level": "5"})


def test_supplier_product_pair_unique():
    from database.errors import ValidationError
    with pytest.raises(ValidationError, match="already exists"):
        E.supplier_products.create({"Supplier_ID": 1, "Product_ID": 101, "Supply_Price": "10", "Lead_Time": "1"})


def test_return_and_refund_workflow():
    rid = E.returns.create({"Order_Item_ID": 4, "Return_Date": "2026-10-15", "Quantity": "1",
                            "Reason": "Wrong colour", "Return_Status": "Approved"})
    fid = E.refunds.create({"Return_ID": rid, "Refund_Date": "2026-10-16", "Amount": "1200", "Refund_Status": "Pending"})
    assert E.refunds.get(fid)["Amount"] == 1200
    from database.errors import ValidationError
    with pytest.raises(ValidationError, match="exceeds"):
        E.refunds.update(fid, {"Refund_Date": "2026-10-16", "Amount": "5000", "Refund_Status": "Pending"})
    with pytest.raises(IntegrityViolation):         # return has a refund
        E.returns.delete(rid)


# ------------------------------------------------------------ payments / shipments
def test_payment_rules():
    with pytest.raises(BusinessRuleError, match="cannot become"):
        payment_service.update_payment(1, "UPI", "Pending", "2026-10-05", "4500.00")      # Completed -> Pending
    with pytest.raises(BusinessRuleError, match="cannot be deleted"):
        payment_service.delete_payment(1)                                                  # Completed
    payment_service.update_payment(1, "UPI", "Refunded", "2026-10-05", "4500.00")
    assert payment_service.get_payment(1)["Payment_Status"] == "Refunded"
    from database.errors import IntegrityViolation as IV
    with pytest.raises(IV, match="already has a payment"):
        payment_service.create_payment(1001, "UPI", "Pending", "2026-10-05", "4500.00")


def test_completing_payment_moves_placed_order_to_processing():
    assert order_service.get_order_details(1004)["order"]["Order_Status"] == "Placed"
    payment_service.update_payment(4, "COD", "Completed", "2026-10-11", "1798.00")
    assert order_service.get_order_details(1004)["order"]["Order_Status"] == "Processing"


def test_shipment_workflow_and_delivery_syncs_order_status():
    shipment_service.update_shipment(3, "DHL", "DH-1", "In Transit", "2026-10-16")
    assert order_service.get_order_details(1004)["order"]["Order_Status"] == "Shipped"
    shipment_service.record_delivery(3, "2026-10-18", "Delivered", "21 Marine Drive, Kochi")
    d = order_service.get_order_details(1004)
    assert d["order"]["Order_Status"] == "Delivered" and d["shipments"][0]["Shipment_Status"] == "Delivered"


def test_cannot_deliver_a_packed_shipment():
    with pytest.raises(BusinessRuleError, match="In Transit"):
        shipment_service.record_delivery(3, "2026-10-18", "Delivered", "x")


def test_duplicate_tracking_number_rejected():
    from database.errors import ValidationError
    with pytest.raises(ValidationError, match="already used"):
        shipment_service.update_shipment(3, "DHL", "BD123456789", "In Transit", "2026-10-16")
