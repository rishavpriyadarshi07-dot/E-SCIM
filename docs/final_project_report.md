# E-Commerce Supply Chain & Intelligent Order Management System (E-SCIM)

**Final Project Report - Database Management Systems (DBMS)**

| | |
|---|---|
| Team | Rishav Priyadarshi - 25BCE2026; Maanya Pankil Patel - 25BCE2021 |
| Course | Database Management Systems (DBMS) |
| Database | MySQL 8.0 (database `retail_system`) |
| Final demonstration | 26 October 2026 |

---

## 1. Abstract

E-SCIM is a relational database application for an e-commerce supply chain. The database (13 tables from Review 2
plus three extension tables) connects suppliers, warehouses, inventory, products, customers, orders, payments,
shipments and deliveries. A Streamlit application backed by MySQL 8.0 provides CRUD operations, parameterised
search, a transactional order workflow with stock control, low-stock reporting, a live SQL Analytics Lab and
database-information pages. Integrity is enforced twice: by application validation and by MySQL constraints
(primary/foreign keys, UNIQUE, CHECK). The system was verified with 148 automated tests on MySQL 8.0.46. Forecasting
and automated replenishment are future scope and are not implemented.

## 2. Problem statement

In many small and medium organisations, customer, product, inventory, supplier, order, payment, shipment and delivery
information is kept in separate spreadsheets, paper records or independent applications (Review 1). This causes limited
multi-warehouse stock visibility, delays in order processing and shipment tracking, manual order handling, data
redundancy and inconsistency, and difficulty in finding the current status of an order or analysing performance.

## 3. Objectives

1. Design a centralised e-commerce supply-chain database.
2. Manage customers, sellers, suppliers and products.
3. Maintain inventory visibility across warehouses.
4. Manage the complete order lifecycle.
5. Track payments, shipments and deliveries.
6. Establish entity relationships and reduce redundancy.
7. Ensure integrity with primary and foreign keys.
8. Support efficient order and inventory management.
9. Provide a foundation for intelligent order management and analytics.

## 4. Existing and proposed systems

**Existing:** data stored separately; orders need several manual steps; warehouse stock and shipment status are hard to
see; duplicate and inconsistent data; integrated reports are difficult; weak coordination between sellers, warehouses
and logistics.

**Proposed (implemented):** one relational database with the flow Customers -> ORDERS -> ORDER_ITEM -> PRODUCT ->
INVENTORY -> WAREHOUSE -> SUPPLIER_PRODUCT -> SUPPLIER; ORDERS -> PAYMENT; ORDERS -> SHIPMENT -> DELIVERY; SELLER ->
PRODUCT. A web application sits on top so the data can be maintained and queried without writing SQL.

## 5. Requirements

**Functional (Review-1 FR1-FR12, all implemented):** FR1-3 customer, seller, product management; FR4-6 supplier,
warehouse, inventory management; FR7-8 order and order-item management; FR9-11 payment, shipment, delivery
management; FR12 supply-chain tracking (search & tracking page, joined order view, tracking by tracking number).
Additional: returns, refunds, reviews; dashboard; SQL Analytics Lab.

**Non-functional:** integrity (constraints + transactions); correctness under concurrent orders (row locks);
security (parameterised SQL, credentials in `.env`, no secrets in messages); usability (sidebar navigation, validation
messages, confirmation before deletes); maintainability (layered modules, tests); portability (runs locally on Windows).
Not provided: authentication/roles, high availability, performance tuning for large data.

## 6. ER diagram and explanation

Review-1 ER diagram (13 entities) is the conceptual model; the live relationship diagram generated from the running
database is `docs/screenshots/09_er_diagram.png` (insert both in the final document).

| Relationship | Cardinality | Implemented as |
|---|---|---|
| CUSTOMER places ORDERS | 1:M | ORDERS.Customer_ID |
| ORDERS contains ORDER_ITEM | 1:M | ORDER_ITEM.Order_ID |
| PRODUCT appears in ORDER_ITEM | 1:M | ORDER_ITEM.Product_ID |
| CATEGORY classifies PRODUCT; SELLER offers PRODUCT | 1:M each | PRODUCT.Category_ID, PRODUCT.Seller_ID |
| SUPPLIER supplies PRODUCT | M:N | junction SUPPLIER_PRODUCT |
| WAREHOUSE stores PRODUCT | M:N | associative INVENTORY (with quantity, reorder level) |
| ORDERS has PAYMENT | 1:1 | PAYMENT.Order_ID UNIQUE |
| ORDERS generates SHIPMENT | 1:M | SHIPMENT.Order_ID |
| WAREHOUSE dispatches SHIPMENT | 1:M | SHIPMENT.Warehouse_ID |
| SHIPMENT has DELIVERY | 1:1 | DELIVERY.Shipment_ID UNIQUE |
| ORDER_ITEM may be RETURNED; RETURN has REFUND | 1:M; 1:1 | RETURNS.Order_Item_ID; REFUND.Return_ID UNIQUE (extension) |
| CUSTOMER reviews PRODUCT | M:N | REVIEW (unique per customer+product) (extension) |

## 7. ER-to-relational mapping

Strong entity -> table; 1:M -> foreign key on the many side; M:N -> junction table holding both foreign keys plus
relationship attributes (SUPPLIER_PRODUCT: supply price and lead time; INVENTORY: quantity, reorder level, last
updated); 1:1 -> foreign key with UNIQUE. `ORDERS` is used instead of the reserved word `ORDER`.

## 8. Final relational schema

PK underlined by `(PK)`; foreign keys by `(FK -> table)`.

```text
CUSTOMER(Customer_ID PK, Name, Email UNIQUE NOT NULL, Phone, Address)
SELLER(Seller_ID PK, Seller_Name, Email UNIQUE, Phone, Address)
CATEGORY(Category_ID PK, Category_Name, Description)
SUPPLIER(Supplier_ID PK, Supplier_Name, Contact_Name, Email UNIQUE, Phone, Address)
WAREHOUSE(Warehouse_ID PK, Warehouse_Name, Location, Capacity)
PRODUCT(Product_ID PK, Product_Name, Description, Price, Category_ID FK->CATEGORY, Seller_ID FK->SELLER)
SUPPLIER_PRODUCT(Supplier_Product_ID PK, Supplier_ID FK->SUPPLIER, Product_ID FK->PRODUCT, Supply_Price, Lead_Time)
INVENTORY(Inventory_ID PK, Warehouse_ID FK->WAREHOUSE, Product_ID FK->PRODUCT, Quantity_Available, Reorder_Level, Last_Updated)
ORDERS(Order_ID PK, Customer_ID FK->CUSTOMER, Order_Date, Order_Status, Total_Amount)
ORDER_ITEM(Order_Item_ID PK, Order_ID FK->ORDERS, Product_ID FK->PRODUCT, Quantity, Unit_Price, Subtotal)
PAYMENT(Payment_ID PK, Order_ID FK->ORDERS UNIQUE, Payment_Date, Payment_Method, Amount, Payment_Status)
SHIPMENT(Shipment_ID PK, Order_ID FK->ORDERS, Warehouse_ID FK->WAREHOUSE, Carrier, Tracking_Number UNIQUE, Shipment_Status, Shipment_Date)
DELIVERY(Delivery_ID PK, Shipment_ID FK->SHIPMENT UNIQUE, Delivery_Date, Delivery_Status, Delivery_Address)
-- extension tables
RETURNS(Return_ID PK, Order_Item_ID FK->ORDER_ITEM, Return_Date, Quantity, Reason, Return_Status)
REFUND(Refund_ID PK, Return_ID FK->RETURNS UNIQUE, Refund_Date, Amount, Refund_Status)
REVIEW(Review_ID PK, Customer_ID FK->CUSTOMER, Product_ID FK->PRODUCT, Rating, Review_Text, Review_Date)
VIEW Active_Shipment_Tracking(Tracking_Number, Carrier, Shipment_Status, Delivery_Status, Delivery_Address)
```
Where this differs from the Review-2 DDL (AUTO_INCREMENT keys, status CHECKs, two UNIQUE pairs, extension tables) and
why: `docs/audit.md`.

## 9. Keys and integrity constraints

* **Entity integrity:** every table has a primary key (AUTO_INCREMENT).
* **Referential integrity:** 17 foreign keys; `ON DELETE CASCADE` for children owned by an order/shipment/seller
  (ORDER_ITEM, PAYMENT, SHIPMENT, DELIVERY, PRODUCT-by-SELLER), `SET NULL` for PRODUCT.Category_ID, default RESTRICT
  elsewhere (e.g. a customer with orders cannot be deleted). The application is stricter than the schema: it refuses
  to delete anything still referenced and only deletes cancelled orders.
* **Domain integrity (22 CHECK constraints, MySQL 8):** Price, Supply_Price, Amount > 0; quantities/stock/lead time
  >= 0; Capacity > 0; Quantity > 0; `Subtotal = Quantity * Unit_Price`; rating 1-5; status columns limited to fixed
  lists.
* **Uniqueness:** customer/seller/supplier e-mail; tracking number; one payment per order; one delivery per shipment;
  one inventory row per (warehouse, product); one supplier row per (supplier, product); one refund per return; one
  review per (customer, product).

## 10. Normalization

* **1NF:** all columns atomic; no repeating groups - order contents are in ORDER_ITEM rather than a list in ORDERS.
* **2NF:** every non-key attribute depends on the whole key. Surrogate single-column keys are used for the
  associative tables, and the natural pair is protected by UNIQUE, so no partial dependencies exist
  (e.g. Quantity_Available depends on the warehouse+product pair as a whole).
* **3NF:** no transitive dependencies: category name lives only in CATEGORY, seller details in SELLER, supplier
  details in SUPPLIER; PRODUCT stores only keys to them.
* **Deliberate, controlled redundancy:** `ORDER_ITEM.Unit_Price` (price at purchase time, so later price changes do not
  rewrite history) and `ORDERS.Total_Amount` / `ORDER_ITEM.Subtotal` (derived values). They are kept consistent by
  the CHECK on Subtotal, by recalculation inside the order transaction, and by a data check on the order screen.

## 11. Technology stack

MySQL 8.0 (InnoDB, CHECK constraints, row-level locking) - Python 3.10+ - Streamlit (UI) - mysql-connector-python
(parameterised queries) - pandas (tables/CSV export) - python-dotenv (`.env`) - pytest (tests).

## 12. System architecture

```text
Browser -> Streamlit (app.py, views/, ui/)         presentation: forms, tables, messages
        -> services/  (validators, entities, order/payment/shipment/inventory/search/reporting)   business logic
        -> database/connection.py  (query / execute / transaction, error translation)            data access
        -> MySQL 8.0  (schema, constraints, view)
```
The UI never builds SQL; services never import Streamlit; only `connection.py` talks to the driver.

## 13. Application modules

Thirteen sidebar sections: Dashboard, Customers, Products & Categories, Sellers & Suppliers, Warehouses & Inventory,
Orders & Order Items, Payments, Shipments & Deliveries, Returns & Refunds, Product Reviews, Search & Tracking, SQL
Analytics Lab, Database Information. Feature list per module: README. Screenshots: `docs/screenshots/01-10`.

## 14. Database connectivity and CRUD

`database/connection.py` opens a short-lived connection per call from `.env` settings, binds every value as `%s`
parameters and translates MySQL errors (1062 duplicate, 1451/1452 foreign key, 3819 CHECK, ...) into plain messages.
One generic CRUD engine (`services/base.py`) driven by entity definitions (`services/entities.py`) provides browse
(search, sort, filter, pagination, CSV), details, create, update and delete for customers, sellers, categories, products,
suppliers, supplier-products, warehouses, inventory, returns, refunds and reviews. Foreign-key dropdowns are loaded
from MySQL. Entities with lifecycle rules (orders, order items, payments, shipments, deliveries, stock) have dedicated services.
Delete first checks `information_schema` for dependent rows and refuses with an explanation; the database foreign
keys remain the final guard. Foreign-key checks are never disabled by the application.

## 15. Important SQL queries (SQL Analytics Lab, `database/queries.sql`)

| Id | Concept | Purpose |
|---|---|---|
| Q1 | SELECT/WHERE/ORDER BY | products at or above a chosen price |
| Q2 | COUNT, SUM, AVG, MIN, MAX | orders, completed payment total, price statistics, stock units |
| Q3 | GROUP BY + HAVING | categories with at least N products and their average price |
| Q4 | 4-table INNER JOIN | customer, order, item, product, status |
| Q5 | LEFT JOIN | shipments incl. those without a delivery record |
| Q6 / Q6b | subquery | above-average-price products; products stocked in a chosen warehouse |
| Q7 | view | `Active_Shipment_Tracking` |
| Q8 | join + column comparison | low-stock report |
| Q9 | parameterised join | order history of a selected customer |
| Q10 / Q10b | join / GROUP BY | payment details; totals by method and status |

Each query is shown with its SQL, the real result returned by MySQL and an explanation. The lab runs only these fixed
SELECT statements with bound parameters; there is no free SQL console. Example verified results (seed data): Q2 -> 7
orders, INR 35,799.00 completed payments, average price 4,199.88, 929 units; Q8 -> Yoga Mat (25/40, West Zone Hub),
Fitness Band (14/25, North Zone Hub), Air Fryer 4L (8/15, West Zone Hub).

## 16. Input validation and transaction handling

**Validation (before SQL):** required fields; e-mail format; phone (7-14 digits); whole numbers; money with <= 2
decimals and > 0; dates (YYYY-MM-DD, 2000-2100); status lists; existing foreign-key targets; uniqueness; stock
sufficiency; orders need at least one valid item. All problems are reported together.

**Transactions:** `place_order` runs inside `transaction()`: validate -> lock stock rows (`SELECT ... FOR UPDATE`) ->
insert ORDERS -> ORDER_ITEM -> deduct stock (guarded `UPDATE ... WHERE qty >= n`) -> SHIPMENT -> PAYMENT -> COMMIT.
Any exception triggers ROLLBACK. Cancel, item edits, shipment dispatch/delivery and payment changes are also single
transactions. **Lifecycle rule:** stock is deducted once, when the first shipment record exists; item edits adjust by
the difference; cancel restores once; split shipments never deduct again. Payments are database records only.

## 17. Test cases and actual results

148 automated tests, **148 passed, 0 failed** (MySQL 8.0.46, Python 3.13, pytest 9.1.1) covering all 17 required
cases plus lifecycle, concurrency, migration, security and UI flows. Details: `docs/test_report.md`; raw log:
`docs/test_run_output.txt`. The suite was run in the Linux build environment; running it on the Windows demo laptop
is a remaining step (`python -m pytest`).

## 18. Screenshots

All captured from the running application against the seeded database (`docs/screenshots/`):
`01_dashboard`, `02_customers_browse`, `03_low_stock_report`, `04_new_order_workflow`, `05_order_details_joined`,
`06_active_shipment_view`, `07_sql_lab_q4_join`, `08_sql_lab_q3_group_having`, `09_er_diagram`, `10_track_shipment`.
Insert them here in the submitted document (Word/PDF). Add your own screenshots of validation messages and of the
pytest run from your laptop.

## 19. Limitations

* No user authentication or role-based access; anyone who opens the app can change data.
* Payments are database records; no payment gateway; one payment per order (Review-1 assumption).
* One warehouse holds an order's stock; split fulfilment from several warehouses is not modelled (extra shipments do
  not move stock).
* Not a multi-user production system: short-lived connections without pooling; no performance tests.
* No forecasting, AI, automated replenishment or real-time stock synchronisation.
* RETURNS/REFUND/REVIEW structures are design decisions (Review 2 gave keys only); returned stock is not put back into inventory automatically.

## 20. Conclusion

The Review-1/Review-2 design was turned into a working, tested application. Records can be created, changed, searched
and deleted under integrity rules; an order can be traced from customer to delivery with JOINs; stock stays consistent
through transactions and row locks; and the SQL concepts of the course are demonstrated live on real MySQL data.

## 21. Future scope (not implemented)

Demand forecasting and automated replenishment from the sales and inventory history; shipment-delay prediction;
real-time stock synchronisation; payment-gateway integration; user accounts and roles; stock returned automatically on
approved returns; multi-warehouse split fulfilment; connection pooling and a REST API.

## 22. Installation and run instructions

See `README.md` (quick start) and `docs/windows_setup.md` (all Windows commands, tests, troubleshooting). Core steps:
`pip install -r requirements.txt` -> copy `.env.example` to `.env` and set DB_USER/DB_PASSWORD ->
`python -m database.setup_db` -> `streamlit run app.py` -> `python -m pytest`.

## 23. Section checklist

Cover page (header table); 1 Abstract; 2 Problem; 3 Objectives; 4 Existing/Proposed; 5 Requirements; 6 ER; 7 Mapping;
8 Schema; 9 Keys/constraints; 10 Normalization; 11 Technology; 12 Architecture; 13 Modules; 14 Connectivity/CRUD;
15 SQL queries; 16 Validation/transactions; 17 Tests; 18 Screenshots; 19 Limitations; 20 Conclusion; 21 Future scope;
22 Installation. (Section numbers in this file are shifted by one against the original 23-item list because the
cover page is the header table.)
