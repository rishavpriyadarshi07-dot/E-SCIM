-- =====================================================================
-- E-SCIM : E-Commerce Supply Chain & Intelligent Order Management System
-- schema.sql  -  MySQL 8.0 (also valid on 9.x)
--
-- INTENDED USE : a FRESH database (or one where these tables do not exist).
-- RE-RUN SAFE  : every table uses CREATE TABLE IF NOT EXISTS, so running the
--                script again never drops or duplicates anything.
-- EXISTING DB  : if you already created the Review-2 tables, run
--                migrate_existing.sql ONCE first (it upgrades them in place),
--                then run this script (it only creates what is missing).
--
-- Source of truth : the CREATE TABLE statements shown in the Review-2 MySQL
-- screenshots (13 tables). Table / column names and data types are kept
-- exactly as in those screenshots. The only differences are listed in
-- docs/audit.md and summarised here:
--   [A] PRIMARY KEY columns are AUTO_INCREMENT so the application can create
--       records (explicit IDs used by the sample data still work).
--   [B] Status columns got named CHECK constraints (permitted values).
--   [C] UNIQUE (Warehouse_ID, Product_ID) on INVENTORY and
--       UNIQUE (Supplier_ID, Product_ID) on SUPPLIER_PRODUCT, as implied by
--       the "composite key" note on Review-2 slide 6.
--   [D] ORDER_ITEM.Subtotal must equal Quantity * Unit_Price.
--   [E] RETURNS, REFUND and REVIEW tables (named on Review-2 slide 6 but
--       without DDL) are created in the clearly marked section at the end.
-- Tables are created in foreign-key dependency order (parents first).
-- =====================================================================

CREATE DATABASE IF NOT EXISTS retail_system;
USE retail_system;

-- ---------------------------------------------------------------------
-- 1. Base entities (no foreign keys)
-- ---------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS CUSTOMER (
    Customer_ID INT NOT NULL AUTO_INCREMENT PRIMARY KEY,
    Name        VARCHAR(100) NOT NULL,
    Email       VARCHAR(100) UNIQUE NOT NULL,
    Phone       VARCHAR(15),
    Address     VARCHAR(255)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS SELLER (
    Seller_ID   INT NOT NULL AUTO_INCREMENT PRIMARY KEY,
    Seller_Name VARCHAR(100) NOT NULL,
    Email       VARCHAR(100) UNIQUE,
    Phone       VARCHAR(15),
    Address     VARCHAR(255)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS CATEGORY (
    Category_ID   INT NOT NULL AUTO_INCREMENT PRIMARY KEY,
    Category_Name VARCHAR(50) NOT NULL,
    Description   TEXT
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS SUPPLIER (
    Supplier_ID   INT NOT NULL AUTO_INCREMENT PRIMARY KEY,
    Supplier_Name VARCHAR(100) NOT NULL,
    Contact_Name  VARCHAR(100),
    Email         VARCHAR(100) UNIQUE,
    Phone         VARCHAR(15),
    Address       VARCHAR(255)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS WAREHOUSE (
    Warehouse_ID   INT NOT NULL AUTO_INCREMENT PRIMARY KEY,
    Warehouse_Name VARCHAR(100) NOT NULL,
    Location       VARCHAR(255),
    Capacity       INT CHECK (Capacity > 0)
) ENGINE=InnoDB;

-- ---------------------------------------------------------------------
-- 2. Entities with foreign keys
-- ---------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS PRODUCT (
    Product_ID   INT NOT NULL AUTO_INCREMENT PRIMARY KEY,
    Product_Name VARCHAR(100) NOT NULL,
    Description  TEXT,
    Price        DECIMAL(10,2) CHECK (Price > 0),
    Category_ID  INT,
    Seller_ID    INT,
    FOREIGN KEY (Category_ID) REFERENCES CATEGORY(Category_ID) ON DELETE SET NULL,
    FOREIGN KEY (Seller_ID)   REFERENCES SELLER(Seller_ID)     ON DELETE CASCADE
) ENGINE=InnoDB AUTO_INCREMENT=101;

CREATE TABLE IF NOT EXISTS SUPPLIER_PRODUCT (
    Supplier_Product_ID INT NOT NULL AUTO_INCREMENT PRIMARY KEY,
    Supplier_ID  INT,
    Product_ID   INT,
    Supply_Price DECIMAL(10,2) CHECK (Supply_Price > 0),
    Lead_Time    INT CHECK (Lead_Time >= 0),
    FOREIGN KEY (Supplier_ID) REFERENCES SUPPLIER(Supplier_ID),
    FOREIGN KEY (Product_ID)  REFERENCES PRODUCT(Product_ID),
    CONSTRAINT uq_supplier_product UNIQUE (Supplier_ID, Product_ID)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS INVENTORY (
    Inventory_ID       INT NOT NULL AUTO_INCREMENT PRIMARY KEY,
    Warehouse_ID       INT,
    Product_ID         INT,
    Quantity_Available INT CHECK (Quantity_Available >= 0),
    Reorder_Level      INT CHECK (Reorder_Level >= 0),
    Last_Updated       DATE,
    FOREIGN KEY (Warehouse_ID) REFERENCES WAREHOUSE(Warehouse_ID),
    FOREIGN KEY (Product_ID)   REFERENCES PRODUCT(Product_ID),
    CONSTRAINT uq_inventory_wh_product UNIQUE (Warehouse_ID, Product_ID)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS ORDERS (
    Order_ID     INT NOT NULL AUTO_INCREMENT PRIMARY KEY,
    Customer_ID  INT,
    Order_Date   DATE,
    Order_Status VARCHAR(50) NOT NULL,
    Total_Amount DECIMAL(10,2) CHECK (Total_Amount >= 0),
    FOREIGN KEY (Customer_ID) REFERENCES CUSTOMER(Customer_ID),
    CONSTRAINT chk_orders_status
        CHECK (Order_Status IN ('Placed','Processing','Shipped','Delivered','Cancelled'))
) ENGINE=InnoDB AUTO_INCREMENT=1001;

CREATE TABLE IF NOT EXISTS ORDER_ITEM (
    Order_Item_ID INT NOT NULL AUTO_INCREMENT PRIMARY KEY,
    Order_ID      INT,
    Product_ID    INT,
    Quantity      INT CHECK (Quantity > 0),
    Unit_Price    DECIMAL(10,2) CHECK (Unit_Price > 0),
    Subtotal      DECIMAL(10,2) CHECK (Subtotal >= 0),
    FOREIGN KEY (Order_ID)   REFERENCES ORDERS(Order_ID) ON DELETE CASCADE,
    FOREIGN KEY (Product_ID) REFERENCES PRODUCT(Product_ID),
    CONSTRAINT chk_order_item_subtotal CHECK (Subtotal = Quantity * Unit_Price)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS PAYMENT (
    Payment_ID     INT NOT NULL AUTO_INCREMENT PRIMARY KEY,
    Order_ID       INT UNIQUE,
    Payment_Date   DATE,
    Payment_Method VARCHAR(50),
    Amount         DECIMAL(10,2) CHECK (Amount > 0),
    Payment_Status VARCHAR(50),
    FOREIGN KEY (Order_ID) REFERENCES ORDERS(Order_ID) ON DELETE CASCADE,
    CONSTRAINT chk_payment_method
        CHECK (Payment_Method IN ('UPI','Credit Card','Debit Card','Net Banking','COD')),
    CONSTRAINT chk_payment_status
        CHECK (Payment_Status IN ('Pending','Completed','Failed','Refunded'))
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS SHIPMENT (
    Shipment_ID     INT NOT NULL AUTO_INCREMENT PRIMARY KEY,
    Order_ID        INT,
    Warehouse_ID    INT,
    Carrier         VARCHAR(100),
    Tracking_Number VARCHAR(100) UNIQUE,
    Shipment_Status VARCHAR(50),
    Shipment_Date   DATE,
    FOREIGN KEY (Order_ID)     REFERENCES ORDERS(Order_ID) ON DELETE CASCADE,
    FOREIGN KEY (Warehouse_ID) REFERENCES WAREHOUSE(Warehouse_ID),
    CONSTRAINT chk_shipment_status
        CHECK (Shipment_Status IN ('Packed','In Transit','Delivered','Cancelled'))
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS DELIVERY (
    Delivery_ID      INT NOT NULL AUTO_INCREMENT PRIMARY KEY,
    Shipment_ID      INT UNIQUE,
    Delivery_Date    DATE,
    Delivery_Status  VARCHAR(50),
    Delivery_Address VARCHAR(255),
    FOREIGN KEY (Shipment_ID) REFERENCES SHIPMENT(Shipment_ID) ON DELETE CASCADE,
    CONSTRAINT chk_delivery_status
        CHECK (Delivery_Status IN ('Pending','Delivered','Failed','Returned'))
) ENGINE=InnoDB;

-- ---------------------------------------------------------------------
-- 3. EXTENSION [E] : RETURNS, REFUND, REVIEW
-- Named on Review-2 slide 6 (keys: return_id/order_item_id, refund_id/
-- return_id, review_id/customer_id/product_id). Review-2 shows no DDL for
-- them, so the non-key columns below are a documented design decision.
-- ---------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS RETURNS (
    Return_ID     INT NOT NULL AUTO_INCREMENT PRIMARY KEY,
    Order_Item_ID INT NOT NULL,
    Return_Date   DATE NOT NULL,
    Quantity      INT NOT NULL CHECK (Quantity > 0),
    Reason        VARCHAR(255),
    Return_Status VARCHAR(30) NOT NULL DEFAULT 'Requested',
    FOREIGN KEY (Order_Item_ID) REFERENCES ORDER_ITEM(Order_Item_ID),
    CONSTRAINT chk_return_status
        CHECK (Return_Status IN ('Requested','Approved','Rejected','Completed'))
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS REFUND (
    Refund_ID     INT NOT NULL AUTO_INCREMENT PRIMARY KEY,
    Return_ID     INT NOT NULL,
    Refund_Date   DATE NOT NULL,
    Amount        DECIMAL(10,2) NOT NULL CHECK (Amount > 0),
    Refund_Status VARCHAR(30) NOT NULL DEFAULT 'Pending',
    FOREIGN KEY (Return_ID) REFERENCES RETURNS(Return_ID),
    CONSTRAINT uq_refund_return UNIQUE (Return_ID),
    CONSTRAINT chk_refund_status
        CHECK (Refund_Status IN ('Pending','Processed','Failed'))
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS REVIEW (
    Review_ID   INT NOT NULL AUTO_INCREMENT PRIMARY KEY,
    Customer_ID INT NOT NULL,
    Product_ID  INT NOT NULL,
    Rating      INT NOT NULL,
    Review_Text TEXT,
    Review_Date DATE NOT NULL,
    FOREIGN KEY (Customer_ID) REFERENCES CUSTOMER(Customer_ID),
    FOREIGN KEY (Product_ID)  REFERENCES PRODUCT(Product_ID),
    CONSTRAINT uq_review_customer_product UNIQUE (Customer_ID, Product_ID),
    CONSTRAINT chk_review_rating CHECK (Rating BETWEEN 1 AND 5)
) ENGINE=InnoDB;
