-- =====================================================================
-- migrate_existing.sql  -  upgrade the Review-2 tables IN PLACE
--
-- WHO NEEDS THIS : you already ran the Review-2 CREATE TABLE statements
--                  and have a populated `retail_system` database.
-- WHAT IT DOES   : adds AUTO_INCREMENT to the primary keys, the status
--                  CHECK constraints, the two UNIQUE pairs and the
--                  Subtotal rule described in schema.sql. No rows are
--                  deleted or changed.
-- RUN ONCE      : it is NOT re-runnable (adding a constraint twice fails).
--                  If it stops half-way, fix the reported row and ask for
--                  help rather than re-running blindly.
-- ORDER         : migrate_existing.sql -> schema.sql (creates RETURNS,
--                  REFUND, REVIEW only) -> views.sql -> seed.sql
-- It will fail with a clear MySQL error if existing rows already violate
-- a new rule (for example an unknown status text) - that is intentional.
-- =====================================================================
USE retail_system;

-- [A] AUTO_INCREMENT primary keys.
-- MySQL refuses to ALTER a column that other tables reference (error 1833)
-- unless foreign-key checks are off. The column TYPE does not change (INT
-- stays INT), so every foreign key remains valid. Checks are switched off
-- for this block ONLY and switched back on immediately afterwards. This is
-- a one-off structural migration; the application itself never disables
-- foreign-key checks.
SET FOREIGN_KEY_CHECKS = 0;
ALTER TABLE CUSTOMER        MODIFY Customer_ID         INT NOT NULL AUTO_INCREMENT;
ALTER TABLE SELLER           MODIFY Seller_ID           INT NOT NULL AUTO_INCREMENT;
ALTER TABLE CATEGORY         MODIFY Category_ID         INT NOT NULL AUTO_INCREMENT;
ALTER TABLE SUPPLIER         MODIFY Supplier_ID         INT NOT NULL AUTO_INCREMENT;
ALTER TABLE WAREHOUSE        MODIFY Warehouse_ID        INT NOT NULL AUTO_INCREMENT;
ALTER TABLE PRODUCT          MODIFY Product_ID          INT NOT NULL AUTO_INCREMENT;
ALTER TABLE SUPPLIER_PRODUCT MODIFY Supplier_Product_ID INT NOT NULL AUTO_INCREMENT;
ALTER TABLE INVENTORY        MODIFY Inventory_ID        INT NOT NULL AUTO_INCREMENT;
ALTER TABLE ORDERS           MODIFY Order_ID            INT NOT NULL AUTO_INCREMENT;
ALTER TABLE ORDER_ITEM       MODIFY Order_Item_ID       INT NOT NULL AUTO_INCREMENT;
ALTER TABLE PAYMENT          MODIFY Payment_ID          INT NOT NULL AUTO_INCREMENT;
ALTER TABLE SHIPMENT         MODIFY Shipment_ID         INT NOT NULL AUTO_INCREMENT;
ALTER TABLE DELIVERY         MODIFY Delivery_ID         INT NOT NULL AUTO_INCREMENT;
SET FOREIGN_KEY_CHECKS = 1;

-- [B] permitted status values
ALTER TABLE ORDERS   ADD CONSTRAINT chk_orders_status
    CHECK (Order_Status IN ('Placed','Processing','Shipped','Delivered','Cancelled'));
ALTER TABLE PAYMENT  ADD CONSTRAINT chk_payment_method
    CHECK (Payment_Method IN ('UPI','Credit Card','Debit Card','Net Banking','COD'));
ALTER TABLE PAYMENT  ADD CONSTRAINT chk_payment_status
    CHECK (Payment_Status IN ('Pending','Completed','Failed','Refunded'));
ALTER TABLE SHIPMENT ADD CONSTRAINT chk_shipment_status
    CHECK (Shipment_Status IN ('Packed','In Transit','Delivered','Cancelled'));
ALTER TABLE DELIVERY ADD CONSTRAINT chk_delivery_status
    CHECK (Delivery_Status IN ('Pending','Delivered','Failed','Returned'));

-- [C] one inventory row per warehouse+product, one supplier row per supplier+product
ALTER TABLE INVENTORY        ADD CONSTRAINT uq_inventory_wh_product UNIQUE (Warehouse_ID, Product_ID);
ALTER TABLE SUPPLIER_PRODUCT ADD CONSTRAINT uq_supplier_product     UNIQUE (Supplier_ID, Product_ID);

-- [D] Subtotal = Quantity * Unit_Price
ALTER TABLE ORDER_ITEM ADD CONSTRAINT chk_order_item_subtotal CHECK (Subtotal = Quantity * Unit_Price);
