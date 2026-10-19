# Live demonstration script (about 9 minutes)

All values below were rehearsed against the seeded database; the numbers shown are the ones you should see.

## Before you start (2 minutes, not part of the 9)

```powershell
.\.venv\Scripts\Activate.ps1
python -m database.setup_db --reset        # type retail_system to confirm: restores the pristine demo data
streamlit run app.py
```
**Re-run the reset before every rehearsal and before the real demo** - the demo creates records
(customer 7, product 109, order 1008), so a second run without a reset would hit "email already exists".
Have MySQL Workbench or a second terminal ready for the test run at the end.

## Sequence

| # | Time | Do this (exact clicks / inputs) | Expected result | Say / SQL concept |
|---|---|---|---|---|
| 1 | 0:00 | Browser at `localhost:8501`. Sidebar footer shows the database. Open **Database Information**. | MySQL version 8.0.x, database `retail_system`, 16 tables with row counts. | "The app is connected to a real MySQL 8 server; this page reads `information_schema`." |
| 2 | 0:45 | **Dashboard**. | Customers 6, Products 8, Orders 7, Suppliers 4, Warehouses 3, Inventory units 929, Open orders 3, Completed payments 5, Low-stock 3, Awaiting delivery 3; charts below. | "Every number is a `COUNT`/`SUM` query - nothing is hard-coded." |
| 3 | 1:30 | **Customers -> Add**. Name `Demo Student`, Email `demo.student@vit.ac.in`, Phone `9876501234`, Address `VIT Chennai` -> *Add customer*. | Green message "Customer #7 was added." | `INSERT`, PRIMARY KEY auto-increment, UNIQUE email. |
| 4 | 2:00 | **Products & Categories -> Products -> Add**. Name `Portable Power Bank`, Price `1499`, Category `1 - Electronics`, Seller `1 - TechHub India` -> Add. Then in the same form try Price `-10`. | "Product #109 was added."; the negative price shows "Price (INR) must be greater than 0." | `CHECK (Price > 0)` and application validation; foreign-key dropdowns come from MySQL. |
| 5 | 3:00 | **Search & Tracking -> Products**: type `speaker`; then clear it and set Minimum `2000`, Maximum `5000`. | Bluetooth Speaker; then exactly 4 products in the range: Bluetooth Speaker, Dumbbell Set 10kg, Fitness Band, Wireless Noise-Cancelling Headphones (the new power bank, 1499, is below 2000). | Parameterised `LIKE` and range `WHERE`. |
| 6 | 3:30 | **Warehouses & Inventory -> Inventory**; filter Warehouse `1 - South Zone Hub`. Note Bluetooth Speaker = 60, USB-C Fast Charger = 300. | Stock per product per warehouse with `OK/LOW`. | `INVENTORY` is the M:N bridge between WAREHOUSE and PRODUCT. |
| 7 | 4:00 | **Orders & Order Items -> New order**. Customer `7 - Demo Student`, Warehouse `1 - South Zone Hub`. Product `103 - Bluetooth Speaker`, Qty `2` -> *Add to order*; Product `106 - USB-C Fast Charger`, Qty `1` -> *Add to order*. Payment method `UPI`, status `Completed` -> **Place order**. | Order total **INR 6,200.00**, stock check "OK" on both lines; message "Order #1008 was placed." | **Transaction**: order + items + stock deduction + shipment + payment commit together (`BEGIN ... COMMIT`). |
| 8 | 5:15 | **Order details** tab (opens on #1008). | Status `Processing`; customer Demo Student; 2 items; payment Completed 6200.00; shipment 5 `Packed` from South Zone Hub. | "This screen is four JOINs: ORDERS-CUSTOMER, ORDER_ITEM-PRODUCT, PAYMENT, SHIPMENT-WAREHOUSE-DELIVERY." |
| 9 | 5:45 | **Shipments & Deliveries -> Update / dispatch**: choose Shipment 5, Status `In Transit`, Carrier `Delhivery`, Tracking `DL900001` -> Save. Then **Record delivery**: Shipment 5 -> status `Delivered` -> Save. Then **Search & Tracking -> Track shipment**: `DL900001`. | Order moves `Shipped` then `Delivered`; tracking shows Demo Student, South Zone Hub, Delivered. Inventory now: Speaker 58, Charger 299. | Status workflow keeps ORDERS consistent with SHIPMENT/DELIVERY. |
| 10 | 6:45 | **Warehouses & Inventory -> Low-stock report**. Then **Adjust stock**: record `6 - West Zone Hub / Air Fryer` (8 units) -> Set to `100` -> Apply. Reopen the report / Dashboard. | Before: 3 rows (Yoga Mat, Fitness Band, Air Fryer). After: 2 rows; dashboard Low-stock = 2. | `WHERE Quantity_Available < Reorder_Level` - column comparison. |
| 11 | 7:30 | **SQL Analytics Lab**: choose `Q3 - GROUP BY and HAVING`, minimum products `2` -> Run, then change to `3` -> Run. Then `Q6 - Subquery`, `Q7 - Database view`. | Q3: 3 categories, then only Electronics. Q6: 3 products above the average price. Q7: 3 active shipments (one with empty delivery columns). | Show the SQL box, the result and the explanation; mention `HAVING` vs `WHERE`, subquery order of execution, view = saved SELECT. |
| 12 | 8:15 | **Invalid input**. Customers -> Add: Email `abc`; then Email `aarav@email.com`. Orders -> New order: Warehouse `2 - West Zone Hub`, Product `104 - Air Fryer 4L`, Qty `9`. Customers -> Delete: customer 1. | "not a valid email"; "already in use"; red "NOT ENOUGH" and Place order disabled (only 8 in stock); "cannot be deleted because other records still refer to it". | Validation + CHECK/UNIQUE/FOREIGN KEY: the database protects integrity. |
| 13 | 8:45 | Terminal: `python -m pytest` (takes ~3 min - **start it earlier** while you talk, or show `docs/test_run_output.txt`). | `148 passed` (or the current number in `docs/test_report.md`). | "Tests run on a separate database; one test forces a crash after every order step and proves the rollback." |

## If something goes wrong

* Red "cannot connect" box: MySQL service not started (`Start-Service MySQL80`) or wrong `.env`; the box tells you which.
* Numbers differ from the table: you did not reset first - run `python -m database.setup_db --reset`, refresh the browser.
* "Email already in use" at step 3: a previous run left customer 7 - reset again.

## Questions faculty often ask (short answers)

* **Why ORDERS and not ORDER?** `ORDER` is a reserved SQL word.
* **Why a separate ORDER_ITEM table?** One order has many products - resolves a 1:M/M:N relationship, 1NF/2NF.
* **Where is the M:N?** SUPPLIER-PRODUCT (junction table SUPPLIER_PRODUCT); WAREHOUSE-PRODUCT via INVENTORY.
* **What stops overselling?** `SELECT ... FOR UPDATE` row locks inside the transaction plus `CHECK (quantity >= 0)`.
* **Is the payment real?** No - it is a database record only; there is no gateway.
* **Is it "intelligent"?** The database is the foundation (low-stock report, analytics); forecasting and automated
  replenishment are future scope and are not implemented.
