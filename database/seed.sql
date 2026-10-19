-- =====================================================================
-- seed.sql  -  sample data for E-SCIM
--
-- Rows marked [R2] are EXACTLY the rows from the Review-2 MySQL screenshots.
-- All other rows were added so that every feature (low stock, split of
-- order states, returns, reviews, ...) has something to show.
--
-- RE-RUN SAFE : every INSERT ends with ON DUPLICATE KEY UPDATE <pk>=<pk>,
-- a no-op, so running the script twice creates no duplicates and does not
-- overwrite edits. To return to a pristine demo state use reset_demo.sql
-- and then run this script again.
--
-- Run order follows foreign-key dependencies (parents first).
--
-- Stock assumption: INVENTORY holds the CURRENT snapshot, already net of
-- every seeded order (including the 'Packed' shipment of order 1004).
-- Seeded orders therefore do not deduct stock again.
-- =====================================================================
USE retail_system;

INSERT INTO CUSTOMER (Customer_ID, Name, Email, Phone, Address) VALUES
 (1, 'Aarav Sharma',  'aarav@email.com',  '9876543210', '12 MG Road, Bengaluru'),          -- [R2]
 (2, 'Priya Singh',   'priya@email.com',  '9123456789', '45 Anna Salai, Chennai'),         -- [R2]
 (3, 'Karthik Raman', 'karthik.raman@email.com', '9845012345', '7 Race Course Road, Coimbatore'),
 (4, 'Meera Nair',    'meera.nair@email.com',    '9447011223', '21 Marine Drive, Kochi'),
 (5, 'Rohan Gupta',   'rohan.gupta@email.com',   '9700123456', '88 Banjara Hills, Hyderabad'),
 (6, 'Ananya Iyer',   'ananya.iyer@email.com',   '9884455667', '14 Besant Nagar, Chennai')
ON DUPLICATE KEY UPDATE Customer_ID = Customer_ID;

INSERT INTO SELLER (Seller_ID, Seller_Name, Email, Phone, Address) VALUES
 (1, 'TechHub India',    'contact@techhub.in',      '9988776655', 'Nehru Place, Delhi'),    -- [R2]
 (2, 'HomeEssentials',   'sales@homessentials.com', '9988776644', 'Andheri, Mumbai'),       -- [R2]
 (3, 'AudioWorld Retail','hello@audioworld.in',     '9988776633', 'T Nagar, Chennai'),
 (4, 'FitLife Store',    'support@fitlife.in',      '9988776622', 'Koramangala, Bengaluru')
ON DUPLICATE KEY UPDATE Seller_ID = Seller_ID;

INSERT INTO CATEGORY (Category_ID, Category_Name, Description) VALUES
 (1, 'Electronics',       'Gadgets, devices, and accessories'),   -- [R2]
 (2, 'Home Appliances',   'Household electronic items'),          -- [R2]
 (3, 'Fitness',           'Exercise and wellness equipment'),
 (4, 'Accessories',       'Chargers, cables and add-ons')
ON DUPLICATE KEY UPDATE Category_ID = Category_ID;

INSERT INTO SUPPLIER (Supplier_ID, Supplier_Name, Contact_Name, Email, Phone, Address) VALUES
 (1, 'Global Electronics Ltd', 'Rahul Mehta',  'rahul@globalelec.com',       '8877665544', 'Pune, Maharashtra'),    -- [R2]
 (2, 'Appliance World',        'Sneha Kapoor', 'sneha@applianceworld.in',    '7766554433', 'Ahmedabad, Gujarat'),   -- [R2]
 (3, 'Sunrise Sports Supplies','Vikram Rao',   'vikram@sunrisesports.in',    '8899001122', 'Hyderabad, Telangana'),
 (4, 'Prime Components Pvt Ltd','Deepa Menon', 'deepa@primecomponents.in',   '8800112233', 'Chennai, Tamil Nadu')
ON DUPLICATE KEY UPDATE Supplier_ID = Supplier_ID;

INSERT INTO WAREHOUSE (Warehouse_ID, Warehouse_Name, Location, Capacity) VALUES
 (1, 'South Zone Hub', 'Chennai, Tamil Nadu',   50000),   -- [R2]
 (2, 'West Zone Hub',  'Mumbai, Maharashtra',   75000),   -- [R2]
 (3, 'North Zone Hub', 'Delhi, National Capital Region', 60000)
ON DUPLICATE KEY UPDATE Warehouse_ID = Warehouse_ID;

INSERT INTO PRODUCT (Product_ID, Product_Name, Description, Price, Category_ID, Seller_ID) VALUES
 (101, 'Wireless Noise-Cancelling Headphones', 'Premium Bluetooth headphones', 4500.00, 1, 1),   -- [R2]
 (102, 'Smart Vacuum Cleaner',                 'Automated robotic vacuum',    12000.00, 2, 2),   -- [R2]
 (103, 'Bluetooth Speaker',    'Portable waterproof speaker',            2500.00, 1, 1),
 (104, 'Air Fryer 4L',         'Digital air fryer with 8 presets',       6500.00, 2, 2),
 (105, 'Yoga Mat',             'Non-slip 6mm exercise mat',               899.00, 3, 4),
 (106, 'USB-C Fast Charger',   '45W USB-C wall charger',                 1200.00, 4, 1),
 (107, 'Fitness Band',         'Heart-rate and sleep tracking band',     3200.00, 1, 1),
 (108, 'Dumbbell Set 10kg',    'Pair of adjustable dumbbells',           2800.00, 3, 4)
ON DUPLICATE KEY UPDATE Product_ID = Product_ID;

INSERT INTO SUPPLIER_PRODUCT (Supplier_Product_ID, Supplier_ID, Product_ID, Supply_Price, Lead_Time) VALUES
 (1, 1, 101, 3000.00, 7),     -- [R2]
 (2, 2, 102, 8500.00, 14),    -- [R2]
 (3, 1, 103, 1600.00, 5),
 (4, 2, 104, 4200.00, 10),
 (5, 3, 105,  450.00, 6),
 (6, 4, 106,  700.00, 4),
 (7, 1, 107, 2100.00, 8),
 (8, 3, 108, 1700.00, 9),
 (9, 4, 101, 3150.00, 5)      -- second supplier for product 101 (shows the M:N relationship)
ON DUPLICATE KEY UPDATE Supplier_Product_ID = Supplier_Product_ID;

INSERT INTO INVENTORY (Inventory_ID, Warehouse_ID, Product_ID, Quantity_Available, Reorder_Level, Last_Updated) VALUES
 (1, 1, 101, 150, 20, '2026-10-01'),   -- [R2]
 (2, 2, 102,  45, 10, '2026-10-02'),   -- [R2]
 (3, 2, 101,  80, 20, '2026-10-03'),
 (4, 1, 102,  12, 10, '2026-10-03'),
 (5, 1, 103,  60, 15, '2026-10-04'),
 (6, 2, 104,   8, 15, '2026-10-04'),   -- LOW STOCK (8 < 15)
 (7, 3, 105, 200, 40, '2026-10-05'),
 (8, 1, 106, 300, 50, '2026-10-05'),
 (9, 3, 107,  14, 25, '2026-10-06'),   -- LOW STOCK (14 < 25)
 (10, 3, 108,  35, 10, '2026-10-06'),
 (11, 2, 105,  25, 40, '2026-10-07')   -- LOW STOCK (25 < 40)
ON DUPLICATE KEY UPDATE Inventory_ID = Inventory_ID;

INSERT INTO ORDERS (Order_ID, Customer_ID, Order_Date, Order_Status, Total_Amount) VALUES
 (1001, 1, '2026-10-05', 'Processing', 4500.00),    -- [R2]  paid, not yet shipped
 (1002, 2, '2026-10-06', 'Shipped',   12000.00),    -- [R2]
 (1003, 3, '2026-10-08', 'Delivered',  6200.00),
 (1004, 4, '2026-10-10', 'Placed',     1798.00),    -- COD, packed, awaiting dispatch
 (1005, 5, '2026-10-12', 'Shipped',    7399.00),
 (1006, 6, '2026-10-14', 'Cancelled',  4500.00),    -- payment failed
 (1007, 1, '2026-10-15', 'Processing', 5700.00)     -- paid, no shipment yet
ON DUPLICATE KEY UPDATE Order_ID = Order_ID;

INSERT INTO ORDER_ITEM (Order_Item_ID, Order_ID, Product_ID, Quantity, Unit_Price, Subtotal) VALUES
 (1, 1001, 101, 1,  4500.00,  4500.00),   -- [R2]
 (2, 1002, 102, 1, 12000.00, 12000.00),   -- [R2]
 (3, 1003, 103, 2,  2500.00,  5000.00),
 (4, 1003, 106, 1,  1200.00,  1200.00),
 (5, 1004, 105, 2,   899.00,  1798.00),
 (6, 1005, 104, 1,  6500.00,  6500.00),
 (7, 1005, 105, 1,   899.00,   899.00),
 (8, 1006, 101, 1,  4500.00,  4500.00),
 (9, 1007, 107, 1,  3200.00,  3200.00),
 (10,1007, 103, 1,  2500.00,  2500.00)
ON DUPLICATE KEY UPDATE Order_Item_ID = Order_Item_ID;

INSERT INTO PAYMENT (Payment_ID, Order_ID, Payment_Date, Payment_Method, Amount, Payment_Status) VALUES
 (1, 1001, '2026-10-05', 'UPI',         4500.00, 'Completed'),   -- [R2]
 (2, 1002, '2026-10-06', 'Credit Card', 12000.00,'Completed'),   -- [R2]
 (3, 1003, '2026-10-08', 'Net Banking', 6200.00, 'Completed'),
 (4, 1004, '2026-10-10', 'COD',         1798.00, 'Pending'),
 (5, 1005, '2026-10-12', 'UPI',         7399.00, 'Completed'),
 (6, 1006, '2026-10-14', 'Credit Card', 4500.00, 'Failed'),
 (7, 1007, '2026-10-15', 'UPI',         5700.00, 'Completed')
ON DUPLICATE KEY UPDATE Payment_ID = Payment_ID;

INSERT INTO SHIPMENT (Shipment_ID, Order_ID, Warehouse_ID, Carrier, Tracking_Number, Shipment_Status, Shipment_Date) VALUES
 (1, 1002, 2, 'BlueDart',  'BD123456789', 'In Transit', '2026-10-07'),   -- [R2]
 (2, 1003, 1, 'Delhivery', 'DL778899',    'Delivered',  '2026-10-08'),
 (3, 1004, 3, NULL,        NULL,          'Packed',     NULL),
 (4, 1005, 2, 'DTDC',      'DT556677',    'In Transit', '2026-10-13')
ON DUPLICATE KEY UPDATE Shipment_ID = Shipment_ID;

INSERT INTO DELIVERY (Delivery_ID, Shipment_ID, Delivery_Date, Delivery_Status, Delivery_Address) VALUES
 (1, 1, '2026-10-09', 'Pending',   '45 Anna Salai, Chennai'),               -- [R2]
 (2, 2, '2026-10-11', 'Delivered', '7 Race Course Road, Coimbatore'),
 (3, 4, '2026-10-16', 'Pending',   '88 Banjara Hills, Hyderabad')
ON DUPLICATE KEY UPDATE Delivery_ID = Delivery_ID;
-- Shipment 3 (Packed) intentionally has NO delivery row: it shows the LEFT JOIN case.

-- Extension tables (see schema.sql section 3)
INSERT INTO RETURNS (Return_ID, Order_Item_ID, Return_Date, Quantity, Reason, Return_Status) VALUES
 (1, 3, '2026-10-13', 1, 'Speaker stopped pairing with phone', 'Approved')
ON DUPLICATE KEY UPDATE Return_ID = Return_ID;

INSERT INTO REFUND (Refund_ID, Return_ID, Refund_Date, Amount, Refund_Status) VALUES
 (1, 1, '2026-10-14', 2500.00, 'Processed')
ON DUPLICATE KEY UPDATE Refund_ID = Refund_ID;

INSERT INTO REVIEW (Review_ID, Customer_ID, Product_ID, Rating, Review_Text, Review_Date) VALUES
 (1, 1, 101, 5, 'Excellent noise cancellation and battery life.', '2026-10-09'),
 (2, 2, 102, 4, 'Cleans well, app could be better.',              '2026-10-10'),
 (3, 3, 103, 4, 'Good sound for the price.',                       '2026-10-12'),
 (4, 3, 106, 5, 'Charges my phone very fast.',                     '2026-10-12')
ON DUPLICATE KEY UPDATE Review_ID = Review_ID;
