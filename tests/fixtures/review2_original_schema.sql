-- Transcribed from the Review-2 MySQL screenshots (appendix 01-11).
-- Used ONLY by tests/test_setup_scripts.py to prove that migrate_existing.sql
-- upgrades a database created exactly as in Review 2. Do not run on real data.
CREATE TABLE CUSTOMER (
    Customer_ID INT PRIMARY KEY,
    Name VARCHAR(100) NOT NULL,
    Email VARCHAR(100) UNIQUE NOT NULL,
    Phone VARCHAR(15),
    Address VARCHAR(255)
);
CREATE TABLE SELLER (
    Seller_ID INT PRIMARY KEY,
    Seller_Name VARCHAR(100) NOT NULL,
    Email VARCHAR(100) UNIQUE,
    Phone VARCHAR(15),
    Address VARCHAR(255)
);
CREATE TABLE CATEGORY (
    Category_ID INT PRIMARY KEY,
    Category_Name VARCHAR(50) NOT NULL,
    Description TEXT
);
CREATE TABLE SUPPLIER (
    Supplier_ID INT PRIMARY KEY,
    Supplier_Name VARCHAR(100) NOT NULL,
    Contact_Name VARCHAR(100),
    Email VARCHAR(100) UNIQUE,
    Phone VARCHAR(15),
    Address VARCHAR(255)
);
CREATE TABLE WAREHOUSE (
    Warehouse_ID INT PRIMARY KEY,
    Warehouse_Name VARCHAR(100) NOT NULL,
    Location VARCHAR(255),
    Capacity INT CHECK (Capacity > 0)
);
CREATE TABLE PRODUCT (
    Product_ID INT PRIMARY KEY,
    Product_Name VARCHAR(100) NOT NULL,
    Description TEXT,
    Price DECIMAL(10,2) CHECK (Price > 0),
    Category_ID INT,
    Seller_ID INT,
    FOREIGN KEY (Category_ID) REFERENCES CATEGORY(Category_ID) ON DELETE SET NULL,
    FOREIGN KEY (Seller_ID) REFERENCES SELLER(Seller_ID) ON DELETE CASCADE
);
CREATE TABLE SUPPLIER_PRODUCT (
    Supplier_Product_ID INT PRIMARY KEY,
    Supplier_ID INT,
    Product_ID INT,
    Supply_Price DECIMAL(10,2) CHECK (Supply_Price > 0),
    Lead_Time INT CHECK (Lead_Time >= 0),
    FOREIGN KEY (Supplier_ID) REFERENCES SUPPLIER(Supplier_ID),
    FOREIGN KEY (Product_ID) REFERENCES PRODUCT(Product_ID)
);
CREATE TABLE INVENTORY (
    Inventory_ID INT PRIMARY KEY,
    Warehouse_ID INT,
    Product_ID INT,
    Quantity_Available INT CHECK (Quantity_Available >= 0),
    Reorder_Level INT CHECK (Reorder_Level >= 0),
    Last_Updated DATE,
    FOREIGN KEY (Warehouse_ID) REFERENCES WAREHOUSE(Warehouse_ID),
    FOREIGN KEY (Product_ID) REFERENCES PRODUCT(Product_ID)
);
CREATE TABLE ORDERS (
    Order_ID INT PRIMARY KEY,
    Customer_ID INT,
    Order_Date DATE,
    Order_Status VARCHAR(50) NOT NULL,
    Total_Amount DECIMAL(10,2) CHECK (Total_Amount >= 0),
    FOREIGN KEY (Customer_ID) REFERENCES CUSTOMER(Customer_ID)
);
CREATE TABLE ORDER_ITEM (
    Order_Item_ID INT PRIMARY KEY,
    Order_ID INT,
    Product_ID INT,
    Quantity INT CHECK (Quantity > 0),
    Unit_Price DECIMAL(10,2) CHECK (Unit_Price > 0),
    Subtotal DECIMAL(10,2) CHECK (Subtotal >= 0),
    FOREIGN KEY (Order_ID) REFERENCES ORDERS(Order_ID) ON DELETE CASCADE,
    FOREIGN KEY (Product_ID) REFERENCES PRODUCT(Product_ID)
);
CREATE TABLE PAYMENT (
    Payment_ID INT PRIMARY KEY,
    Order_ID INT UNIQUE,
    Payment_Date DATE,
    Payment_Method VARCHAR(50),
    Amount DECIMAL(10,2) CHECK (Amount > 0),
    Payment_Status VARCHAR(50),
    FOREIGN KEY (Order_ID) REFERENCES ORDERS(Order_ID) ON DELETE CASCADE
);
CREATE TABLE SHIPMENT (
    Shipment_ID INT PRIMARY KEY,
    Order_ID INT,
    Warehouse_ID INT,
    Carrier VARCHAR(100),
    Tracking_Number VARCHAR(100) UNIQUE,
    Shipment_Status VARCHAR(50),
    Shipment_Date DATE,
    FOREIGN KEY (Order_ID) REFERENCES ORDERS(Order_ID) ON DELETE CASCADE,
    FOREIGN KEY (Warehouse_ID) REFERENCES WAREHOUSE(Warehouse_ID)
);
CREATE TABLE DELIVERY (
    Delivery_ID INT PRIMARY KEY,
    Shipment_ID INT UNIQUE,
    Delivery_Date DATE,
    Delivery_Status VARCHAR(50),
    Delivery_Address VARCHAR(255),
    FOREIGN KEY (Shipment_ID) REFERENCES SHIPMENT(Shipment_ID) ON DELETE CASCADE
);
CREATE VIEW Active_Shipment_Tracking AS
SELECT s.Tracking_Number, s.Carrier, s.Shipment_Status, d.Delivery_Status, d.Delivery_Address
FROM SHIPMENT s
LEFT JOIN DELIVERY d ON s.Shipment_ID = d.Shipment_ID
WHERE s.Shipment_Status != 'Delivered';
