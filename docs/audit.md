# Audit of Review 1 and Review 2 - what the implementation is based on

This file records which source was treated as authoritative, where the two reviews disagree, and every
decision taken. Nothing was renamed silently.

## 1. Rule used to resolve conflicts

1. **The MySQL screenshots in Review 2 (the actual `CREATE TABLE`, `INSERT`, `CREATE VIEW` and `SELECT`
   statements)** are the source of truth for table names, column names, data types and sample data.
2. Review 1 (problem analysis, 13 entities, cardinalities, ER diagram) is the source for the **conceptual**
   design and the business rules (for example "one payment per order", "an order can have several shipments").
3. Review 2 slide text that contradicts the SQL is treated as a documentation slip, not as a schema change.

## 2. Verified schema (13 tables + 1 view, database `retail_system`)

| Table | Primary key | Foreign keys | Notes from the Review-2 DDL |
|---|---|---|---|
| CUSTOMER | Customer_ID | - | Email UNIQUE NOT NULL |
| SELLER | Seller_ID | - | Email UNIQUE |
| CATEGORY | Category_ID | - | |
| SUPPLIER | Supplier_ID | - | Email UNIQUE |
| WAREHOUSE | Warehouse_ID | - | CHECK Capacity > 0 |
| PRODUCT | Product_ID | Category_ID (SET NULL), Seller_ID (CASCADE) | CHECK Price > 0 |
| SUPPLIER_PRODUCT | Supplier_Product_ID | Supplier_ID, Product_ID | CHECK Supply_Price > 0, Lead_Time >= 0 |
| INVENTORY | Inventory_ID | Warehouse_ID, Product_ID | CHECK quantities >= 0 |
| ORDERS | Order_ID | Customer_ID | CHECK Total_Amount >= 0 |
| ORDER_ITEM | Order_Item_ID | Order_ID (CASCADE), Product_ID | CHECKs on Quantity, Unit_Price, Subtotal |
| PAYMENT | Payment_ID | Order_ID UNIQUE (CASCADE) | one payment per order (1:1) |
| SHIPMENT | Shipment_ID | Order_ID (CASCADE), Warehouse_ID | Tracking_Number UNIQUE |
| DELIVERY | Delivery_ID | Shipment_ID UNIQUE (CASCADE) | one delivery per shipment (1:1) |
| VIEW Active_Shipment_Tracking | - | - | SHIPMENT LEFT JOIN DELIVERY WHERE status != 'Delivered' |

## 3. Inconsistencies found and how they were handled

| # | Inconsistency | Decision |
|---|---|---|
| 1 | Review 2 slide 5 says `PRODUCT.supplier_id` "stores the preferred supplier". The Review-2 DDL gives PRODUCT a `Seller_ID` and **no** supplier column; Review 1 also has SELLER -> PRODUCT. | Followed the DDL and Review 1: PRODUCT has `Category_ID` and `Seller_ID`. The supplier link lives only in SUPPLIER_PRODUCT (M:N). No `supplier_id` column was invented. |
| 2 | Review 2 slide 5 describes SUPPLIER_PRODUCT and INVENTORY with "composite PK". The DDL (and Review 1) use surrogate keys `Supplier_Product_ID`, `Inventory_ID`. | Kept the surrogate primary keys from the DDL and added `UNIQUE (Supplier_ID, Product_ID)` / `UNIQUE (Warehouse_ID, Product_ID)` so the intent of the "composite key" (one row per pair) is still enforced. |
| 3 | Review 2 slide 5 lists RETURNS, REFUND and REVIEW (with keys) but Review 1 has 13 entities without them and no DDL exists for them. | Created the three tables in a clearly marked **extension** section of `schema.sql` using only the keys named on the slide (`return_id/order_item_id`, `refund_id/return_id`, `review_id/customer_id/product_id`). Non-key columns are documented design decisions. |
| 3a | Review 2 slide 4 uses lower-case sample names (`customer_id`, `full_name`) as illustrations. | Illustrative only; the DDL names (`Customer_ID`, `Name`) are used. |
| 4 | Review 2 slide 1 mentions "reviews" in customer data, while the 13-entity list has no REVIEW. | Same resolution as #3. |
| 5 | The words "intelligent", forecasting, automated replenishment, delay prediction appear in both reviews. | Both reviews label them **future scope**. They are *not* implemented; the project only provides the data foundation and the low-stock report. |
| 6 | The application needs to create rows without the user typing IDs. | Primary keys are `AUTO_INCREMENT` (explicit IDs in the seed data still work). `ORDERS` starts at 1001 and `PRODUCT` at 101, matching the sample IDs. |

## 4. Differences between the Review-2 DDL and `schema.sql`

Everything not listed here is character-for-character the Review-2 definition.

* [A] `AUTO_INCREMENT` on every primary key.
* [B] Named `CHECK` constraints for status columns: order (`Placed, Processing, Shipped, Delivered,
  Cancelled`), payment method (`UPI, Credit Card, Debit Card, Net Banking, COD`), payment status
  (`Pending, Completed, Failed, Refunded`), shipment status (`Packed, In Transit, Delivered, Cancelled`),
  delivery status (`Pending, Delivered, Failed, Returned`). The values cover every value used in the
  Review-2 sample data plus the states the application needs.
* [C] Two UNIQUE pairs (see #2 above).
* [D] `CHECK (Subtotal = Quantity * Unit_Price)` on ORDER_ITEM.
* [E] RETURNS, REFUND, REVIEW tables (see #3).
* The `Active_Shipment_Tracking` view additionally hides `'Cancelled'` shipments (a status the application
  introduces); same columns, same LEFT JOIN.

## 5. Sample data

The two customers, two sellers, two categories, two suppliers, two warehouses, two products, supplier-product
rows, inventory rows, two orders, order items, payments, one shipment and one delivery shown in the Review-2
screenshots are kept **unchanged** (marked `[R2]` in `seed.sql`). Extra rows were added so that every feature
has data: 4 more customers, 5 more orders, split of statuses, 3 low-stock records, one shipment without a
delivery (to show the LEFT JOIN), a return, a refund and four reviews.

## 6. Existing database vs fresh database

* **Fresh MySQL:** `python -m database.setup_db` (or run `schema.sql`, `views.sql`, `seed.sql`).
* **You already created the Review-2 tables:** run `migrate_existing.sql` **once** (upgrades the tables in
  place and keeps the rows), then `schema.sql` (creates only RETURNS/REFUND/REVIEW), `views.sql`, `seed.sql`.
  This path was tested automatically against the original Review-2 DDL
  (`tests/test_setup_scripts.py::test_migration_upgrades_a_review2_database_without_losing_rows`).

## 7. Project structure decisions

* Streamlit treats a folder named `pages/` as automatic multi-page navigation, which would clash with the
  required sidebar. The page modules therefore live in `views/`, and shared widgets in `ui/`.
* One generic, schema-driven CRUD engine (`services/base.py` + `services/entities.py`) serves customers,
  sellers, categories, products, suppliers, supplier-products, warehouses, inventory, returns, refunds and
  reviews. Entities with lifecycle rules (orders, payments, shipments, deliveries, stock) have dedicated
  services. Separate `customer_service.py` / `product_service.py` files would only have duplicated the engine.
* Extra service `search_service.py` holds the joined searches (product price range, supplier filter, tracking).
