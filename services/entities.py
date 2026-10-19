"""Entity specifications for the generic CRUD engine.

One :class:`EntitySpec` per table that is maintained through the generic
screens. Orders, order items, payments, shipments and deliveries carry
lifecycle rules (stock, status, totals) and therefore have dedicated services;
their *listing* specs live next to those services.
"""
from __future__ import annotations

from services.base import EntityService, EntitySpec, Field, FkSource
from services import rules

# Allowed values (must match the CHECK constraints in database/schema.sql)
ORDER_STATUSES = ("Placed", "Processing", "Shipped", "Delivered", "Cancelled")
PAYMENT_METHODS = ("UPI", "Credit Card", "Debit Card", "Net Banking", "COD")
PAYMENT_STATUSES = ("Pending", "Completed", "Failed", "Refunded")
SHIPMENT_STATUSES = ("Packed", "In Transit", "Delivered", "Cancelled")
DELIVERY_STATUSES = ("Pending", "Delivered", "Failed", "Returned")
RETURN_STATUSES = ("Requested", "Approved", "Rejected", "Completed")
REFUND_STATUSES = ("Pending", "Processed", "Failed")

# --- reusable foreign-key sources -----------------------------------------------------
FK_CUSTOMER = FkSource("CUSTOMER", "Customer_ID", "CONCAT(Customer_ID, ' - ', Name)")
FK_SELLER = FkSource("SELLER", "Seller_ID", "CONCAT(Seller_ID, ' - ', Seller_Name)")
FK_CATEGORY = FkSource("CATEGORY", "Category_ID", "CONCAT(Category_ID, ' - ', Category_Name)")
FK_SUPPLIER = FkSource("SUPPLIER", "Supplier_ID", "CONCAT(Supplier_ID, ' - ', Supplier_Name)")
FK_WAREHOUSE = FkSource("WAREHOUSE", "Warehouse_ID",
                        "CONCAT(Warehouse_ID, ' - ', Warehouse_Name, ' (', COALESCE(Location, ''), ')')")
FK_PRODUCT = FkSource("PRODUCT", "Product_ID", "CONCAT(Product_ID, ' - ', Product_Name)")
FK_ORDER = FkSource("ORDERS", "Order_ID",
                    "CONCAT('Order ', Order_ID, ' (', Order_Status, ', ', Total_Amount, ')')")
FK_ORDER_ITEM = FkSource(
    "ORDER_ITEM", "Order_Item_ID",
    "CONCAT('Item ', Order_Item_ID, ': order ', Order_ID, ' / ', "
    "(SELECT p.Product_Name FROM PRODUCT p WHERE p.Product_ID = ORDER_ITEM.Product_ID), "
    "' x', Quantity)")
FK_RETURN = FkSource("RETURNS", "Return_ID",
                     "CONCAT('Return ', Return_ID, ' (item ', Order_Item_ID, ', ', Return_Status, ')')")

# --- specifications ---------------------------------------------------------------------
CUSTOMER = EntitySpec(
    key="customer", title="Customer", table="CUSTOMER", pk="Customer_ID",
    fields=(
        Field("Name", "Name", required=True, max_len=100),
        Field("Email", "Email", "email", required=True, max_len=100, unique=True),
        Field("Phone", "Phone", "phone"),
        Field("Address", "Address", max_len=255),
    ),
    select_sql="c.Customer_ID AS ID, c.Name, c.Email, c.Phone, c.Address",
    from_sql="CUSTOMER c",
    search_columns=("c.Name", "c.Email", "c.Phone", "CAST(c.Customer_ID AS CHAR)"),
    order_columns=("ID", "Name", "Email"), default_order="ID",
    label_sql="CONCAT(c.Customer_ID, ' - ', c.Name)",
)

SELLER = EntitySpec(
    key="seller", title="Seller", table="SELLER", pk="Seller_ID",
    fields=(
        Field("Seller_Name", "Seller name", required=True, max_len=100),
        Field("Email", "Email", "email", max_len=100, unique=True),
        Field("Phone", "Phone", "phone"),
        Field("Address", "Address", max_len=255),
    ),
    select_sql="s.Seller_ID AS ID, s.Seller_Name AS Seller, s.Email, s.Phone, s.Address",
    from_sql="SELLER s",
    search_columns=("s.Seller_Name", "s.Email", "s.Phone", "CAST(s.Seller_ID AS CHAR)"),
    order_columns=("ID", "Seller", "Email"), default_order="ID",
    label_sql="CONCAT(s.Seller_ID, ' - ', s.Seller_Name)",
)

CATEGORY = EntitySpec(
    key="category", title="Category", table="CATEGORY", pk="Category_ID",
    fields=(
        Field("Category_Name", "Category name", required=True, max_len=50),
        Field("Description", "Description", "textarea"),
    ),
    select_sql="c.Category_ID AS ID, c.Category_Name AS Category, c.Description",
    from_sql="CATEGORY c",
    search_columns=("c.Category_Name", "c.Description", "CAST(c.Category_ID AS CHAR)"),
    order_columns=("ID", "Category"), default_order="ID",
    label_sql="CONCAT(c.Category_ID, ' - ', c.Category_Name)",
)

PRODUCT = EntitySpec(
    key="product", title="Product", table="PRODUCT", pk="Product_ID",
    fields=(
        Field("Product_Name", "Product name", required=True, max_len=100),
        Field("Description", "Description", "textarea"),
        Field("Price", "Price (INR)", "decimal", required=True, positive=True,
              help="Selling price per unit, must be greater than 0."),
        Field("Category_ID", "Category", "fk", required=True, fk=FK_CATEGORY),
        Field("Seller_ID", "Seller", "fk", required=True, fk=FK_SELLER),
    ),
    select_sql=("p.Product_ID AS ID, p.Product_Name AS Product, p.Description, p.Price, "
                "c.Category_Name AS Category, s.Seller_Name AS Seller"),
    from_sql=("PRODUCT p LEFT JOIN CATEGORY c ON c.Category_ID = p.Category_ID "
              "LEFT JOIN SELLER s ON s.Seller_ID = p.Seller_ID"),
    search_columns=("p.Product_Name", "p.Description", "c.Category_Name", "s.Seller_Name",
                    "CAST(p.Product_ID AS CHAR)"),
    order_columns=("ID", "Product", "Price", "Category", "Seller"), default_order="ID",
    label_sql="CONCAT(p.Product_ID, ' - ', p.Product_Name)",
    filter_columns={"Category": "p.Category_ID", "Seller": "p.Seller_ID"},
)

SUPPLIER = EntitySpec(
    key="supplier", title="Supplier", table="SUPPLIER", pk="Supplier_ID",
    fields=(
        Field("Supplier_Name", "Supplier name", required=True, max_len=100),
        Field("Contact_Name", "Contact person", max_len=100),
        Field("Email", "Email", "email", max_len=100, unique=True),
        Field("Phone", "Phone", "phone"),
        Field("Address", "Address", max_len=255),
    ),
    select_sql=("s.Supplier_ID AS ID, s.Supplier_Name AS Supplier, s.Contact_Name AS Contact, "
                "s.Email, s.Phone, s.Address"),
    from_sql="SUPPLIER s",
    search_columns=("s.Supplier_Name", "s.Contact_Name", "s.Email", "s.Address",
                    "CAST(s.Supplier_ID AS CHAR)"),
    order_columns=("ID", "Supplier", "Email"), default_order="ID",
    label_sql="CONCAT(s.Supplier_ID, ' - ', s.Supplier_Name)",
)

SUPPLIER_PRODUCT = EntitySpec(
    key="supplier_product", title="Supplier product", table="SUPPLIER_PRODUCT", pk="Supplier_Product_ID",
    fields=(
        Field("Supplier_ID", "Supplier", "fk", required=True, fk=FK_SUPPLIER, editable=False),
        Field("Product_ID", "Product", "fk", required=True, fk=FK_PRODUCT, editable=False),
        Field("Supply_Price", "Supply price (INR)", "decimal", required=True, positive=True),
        Field("Lead_Time", "Lead time (days)", "int", required=True, minimum=0, maximum=3650),
    ),
    select_sql=("sp.Supplier_Product_ID AS ID, s.Supplier_Name AS Supplier, p.Product_Name AS Product, "
                "sp.Supply_Price, sp.Lead_Time"),
    from_sql=("SUPPLIER_PRODUCT sp JOIN SUPPLIER s ON s.Supplier_ID = sp.Supplier_ID "
              "JOIN PRODUCT p ON p.Product_ID = sp.Product_ID"),
    search_columns=("s.Supplier_Name", "p.Product_Name", "CAST(sp.Supplier_Product_ID AS CHAR)"),
    order_columns=("ID", "Supplier", "Product", "Supply_Price", "Lead_Time"), default_order="ID",
    label_sql="CONCAT(sp.Supplier_Product_ID, ' - ', s.Supplier_Name, ' / ', p.Product_Name)",
    unique_together=(("Supplier_ID", "Product_ID"),),
    filter_columns={"Supplier": "sp.Supplier_ID", "Product": "sp.Product_ID"},
)

WAREHOUSE = EntitySpec(
    key="warehouse", title="Warehouse", table="WAREHOUSE", pk="Warehouse_ID",
    fields=(
        Field("Warehouse_Name", "Warehouse name", required=True, max_len=100),
        Field("Location", "Location", max_len=255),
        Field("Capacity", "Capacity (units)", "int", required=True, minimum=1),
    ),
    select_sql="w.Warehouse_ID AS ID, w.Warehouse_Name AS Warehouse, w.Location, w.Capacity",
    from_sql="WAREHOUSE w",
    search_columns=("w.Warehouse_Name", "w.Location", "CAST(w.Warehouse_ID AS CHAR)"),
    order_columns=("ID", "Warehouse", "Location", "Capacity"), default_order="ID",
    label_sql="CONCAT(w.Warehouse_ID, ' - ', w.Warehouse_Name)",
)

INVENTORY = EntitySpec(
    key="inventory", title="Inventory", table="INVENTORY", pk="Inventory_ID",
    fields=(
        Field("Warehouse_ID", "Warehouse", "fk", required=True, fk=FK_WAREHOUSE, editable=False),
        Field("Product_ID", "Product", "fk", required=True, fk=FK_PRODUCT, editable=False),
        Field("Quantity_Available", "Quantity available", "int", required=True, minimum=0),
        Field("Reorder_Level", "Reorder level", "int", required=True, minimum=0,
              help="Stock below this number is reported as low stock."),
        Field("Last_Updated", "Last updated", "date", auto="today", in_form=False),
    ),
    select_sql=("i.Inventory_ID AS ID, w.Warehouse_Name AS Warehouse, p.Product_Name AS Product, "
                "i.Quantity_Available AS Quantity, i.Reorder_Level AS Reorder_Level, "
                "CASE WHEN i.Quantity_Available < i.Reorder_Level THEN 'LOW' ELSE 'OK' END AS Stock_Status, "
                "i.Last_Updated AS Last_Updated"),
    from_sql=("INVENTORY i JOIN WAREHOUSE w ON w.Warehouse_ID = i.Warehouse_ID "
              "JOIN PRODUCT p ON p.Product_ID = i.Product_ID"),
    search_columns=("w.Warehouse_Name", "p.Product_Name", "w.Location", "CAST(i.Inventory_ID AS CHAR)"),
    order_columns=("ID", "Warehouse", "Product", "Quantity", "Reorder_Level", "Stock_Status", "Last_Updated"),
    default_order="ID",
    label_sql="CONCAT(i.Inventory_ID, ' - ', w.Warehouse_Name, ' / ', p.Product_Name, ' (', i.Quantity_Available, ')')",
    unique_together=(("Warehouse_ID", "Product_ID"),),
    filter_columns={"Warehouse": "i.Warehouse_ID", "Product": "i.Product_ID"},
)

RETURNS = EntitySpec(
    key="returns", title="Return", table="RETURNS", pk="Return_ID",
    fields=(
        Field("Order_Item_ID", "Order item", "fk", required=True, fk=FK_ORDER_ITEM, editable=False),
        Field("Return_Date", "Return date", "date", required=True),
        Field("Quantity", "Quantity returned", "int", required=True, minimum=1),
        Field("Reason", "Reason", max_len=255),
        Field("Return_Status", "Return status", "choice", required=True, choices=RETURN_STATUSES),
    ),
    select_sql=("r.Return_ID AS ID, o.Order_ID AS Order_ID, p.Product_Name AS Product, r.Return_Date AS Return_Date, "
                "r.Quantity, r.Reason, r.Return_Status AS Status"),
    from_sql=("RETURNS r JOIN ORDER_ITEM oi ON oi.Order_Item_ID = r.Order_Item_ID "
              "JOIN ORDERS o ON o.Order_ID = oi.Order_ID JOIN PRODUCT p ON p.Product_ID = oi.Product_ID"),
    search_columns=("p.Product_Name", "r.Reason", "r.Return_Status", "CAST(r.Return_ID AS CHAR)",
                    "CAST(o.Order_ID AS CHAR)"),
    order_columns=("ID", "Order_ID", "Product", "Return_Date", "Status"), default_order="ID",
    label_sql="CONCAT('Return ', r.Return_ID, ' - order ', o.Order_ID, ' / ', p.Product_Name, ' (', r.Return_Status, ')')",
    filter_columns={"Status": "r.Return_Status"},
    validate=rules.validate_return,
)

REFUND = EntitySpec(
    key="refund", title="Refund", table="REFUND", pk="Refund_ID",
    fields=(
        Field("Return_ID", "Return", "fk", required=True, fk=FK_RETURN, editable=False, unique=True),
        Field("Refund_Date", "Refund date", "date", required=True),
        Field("Amount", "Amount (INR)", "decimal", required=True, positive=True),
        Field("Refund_Status", "Refund status", "choice", required=True, choices=REFUND_STATUSES),
    ),
    select_sql=("rf.Refund_ID AS ID, rf.Return_ID AS Return_ID, rf.Refund_Date AS Refund_Date, "
                "rf.Amount, rf.Refund_Status AS Status"),
    from_sql="REFUND rf",
    search_columns=("rf.Refund_Status", "CAST(rf.Refund_ID AS CHAR)", "CAST(rf.Return_ID AS CHAR)"),
    order_columns=("ID", "Return_ID", "Refund_Date", "Amount", "Status"), default_order="ID",
    label_sql="CONCAT('Refund ', rf.Refund_ID, ' (return ', rf.Return_ID, ', ', rf.Amount, ')')",
    filter_columns={"Status": "rf.Refund_Status"},
    validate=rules.validate_refund,
)

REVIEW = EntitySpec(
    key="review", title="Review", table="REVIEW", pk="Review_ID",
    fields=(
        Field("Customer_ID", "Customer", "fk", required=True, fk=FK_CUSTOMER, editable=False),
        Field("Product_ID", "Product", "fk", required=True, fk=FK_PRODUCT, editable=False),
        Field("Rating", "Rating (1-5)", "int", required=True, minimum=1, maximum=5),
        Field("Review_Text", "Review", "textarea"),
        Field("Review_Date", "Review date", "date", required=True),
    ),
    select_sql=("rv.Review_ID AS ID, c.Name AS Customer, p.Product_Name AS Product, rv.Rating, "
                "rv.Review_Text AS Review, rv.Review_Date AS Review_Date"),
    from_sql=("REVIEW rv JOIN CUSTOMER c ON c.Customer_ID = rv.Customer_ID "
              "JOIN PRODUCT p ON p.Product_ID = rv.Product_ID"),
    search_columns=("c.Name", "p.Product_Name", "rv.Review_Text", "CAST(rv.Review_ID AS CHAR)"),
    order_columns=("ID", "Customer", "Product", "Rating", "Review_Date"), default_order="ID",
    label_sql="CONCAT('Review ', rv.Review_ID, ' - ', c.Name, ' on ', p.Product_Name)",
    filter_columns={"Product": "rv.Product_ID", "Customer": "rv.Customer_ID", "Rating": "rv.Rating"},
    unique_together=(("Customer_ID", "Product_ID"),),
    validate=rules.validate_review,
)

customers = EntityService(CUSTOMER)
sellers = EntityService(SELLER)
categories = EntityService(CATEGORY)
products = EntityService(PRODUCT)
suppliers = EntityService(SUPPLIER)
supplier_products = EntityService(SUPPLIER_PRODUCT)
warehouses = EntityService(WAREHOUSE)
inventory = EntityService(INVENTORY)
returns = EntityService(RETURNS)
refunds = EntityService(REFUND)
reviews = EntityService(REVIEW)
