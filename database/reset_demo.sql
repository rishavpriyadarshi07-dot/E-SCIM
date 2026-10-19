-- =====================================================================
-- reset_demo.sql  -  return the DEMO database to a pristine state
--
-- !! DELETES ALL ROWS in every E-SCIM table of the database named below !!
-- Use only on the demonstration database. Never run it on data you want
-- to keep.
--
-- It does NOT disable foreign-key checks: rows are removed child-first so
-- every constraint stays enforced. Table structure is untouched.
--
-- Usage (from the project folder):
--   mysql -u <user> -p < database/reset_demo.sql
--   mysql -u <user> -p < database/seed.sql
-- or in one step:  python -m database.setup_db --reset
-- =====================================================================
USE retail_system;

DELETE FROM REFUND;
DELETE FROM RETURNS;
DELETE FROM REVIEW;
DELETE FROM DELIVERY;
DELETE FROM SHIPMENT;
DELETE FROM PAYMENT;
DELETE FROM ORDER_ITEM;
DELETE FROM ORDERS;
DELETE FROM INVENTORY;
DELETE FROM SUPPLIER_PRODUCT;
DELETE FROM PRODUCT;
DELETE FROM WAREHOUSE;
DELETE FROM SUPPLIER;
DELETE FROM CATEGORY;
DELETE FROM SELLER;
DELETE FROM CUSTOMER;

-- Restart the AUTO_INCREMENT counters (an empty table restarts at 1).
ALTER TABLE REFUND           AUTO_INCREMENT = 1;
ALTER TABLE RETURNS          AUTO_INCREMENT = 1;
ALTER TABLE REVIEW           AUTO_INCREMENT = 1;
ALTER TABLE DELIVERY         AUTO_INCREMENT = 1;
ALTER TABLE SHIPMENT         AUTO_INCREMENT = 1;
ALTER TABLE PAYMENT          AUTO_INCREMENT = 1;
ALTER TABLE ORDER_ITEM       AUTO_INCREMENT = 1;
ALTER TABLE ORDERS           AUTO_INCREMENT = 1001;
ALTER TABLE INVENTORY        AUTO_INCREMENT = 1;
ALTER TABLE SUPPLIER_PRODUCT AUTO_INCREMENT = 1;
ALTER TABLE PRODUCT          AUTO_INCREMENT = 101;
ALTER TABLE WAREHOUSE        AUTO_INCREMENT = 1;
ALTER TABLE SUPPLIER         AUTO_INCREMENT = 1;
ALTER TABLE CATEGORY         AUTO_INCREMENT = 1;
ALTER TABLE SELLER           AUTO_INCREMENT = 1;
ALTER TABLE CUSTOMER         AUTO_INCREMENT = 1;
