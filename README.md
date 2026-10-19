# E-SCIM | Intelligent Order Management System

**E-Commerce Supply Chain & Intelligent Order Management System** - DBMS course project (MySQL 8.0 + Python + Streamlit)

| Team member | Register no. |
|---|---|
| Rishav Priyadarshi | 25BCE2026 |
| Maanya Pankil Patel | 25BCE2021 |

Final demonstration: 26 October 2026.

E-SCIM turns the Review-1 / Review-2 database design (13 tables + the `Active_Shipment_Tracking` view) into a working
application: real MySQL connectivity, CRUD for every entity, search, an order workflow with transactions and
stock control, low-stock reporting and a SQL Analytics Lab. "Intelligent" features such as demand forecasting or
automated replenishment are **future scope only** and are *not* implemented (see the report, section 22).

## Quick start (Windows - full guide in [docs/windows_setup.md](docs/windows_setup.md))

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
copy .env.example .env            # then edit .env: DB_USER and DB_PASSWORD
python -m database.setup_db       # creates database retail_system, tables, view and demo data (re-runnable)
streamlit run app.py
```

Run the automated tests (they use the separate database `retail_system_test`, never your demo data):

```powershell
python -m pytest
```

## What the application does

| Sidebar section | Features (all against MySQL) |
|---|---|
| Dashboard | 10 live KPIs, 6 charts, low-stock table, recent orders |
| Customers | Browse / search / sort / paginate, details + order history, add, edit, delete |
| Products & Categories | CRUD, category/seller filters, price validation |
| Sellers & Suppliers | CRUD for sellers, suppliers and the supplier-product (M:N) links |
| Warehouses & Inventory | Inventory CRUD, validated stock adjustment, low-stock report, stock per warehouse, warehouse CRUD |
| Orders & Order Items | Guided order workflow (stock check, totals, payment record, shipment) in one transaction; search; full connected view; edit items, cancel, delete |
| Payments | Records only (no gateway): add, status workflow, search, delete rules |
| Shipments & Deliveries | Create, dispatch, record delivery, search, `Active_Shipment_Tracking` view |
| Returns & Refunds | CRUD with business rules (delivered items only, refund <= value) |
| Product Reviews | CRUD (verified purchase, 1-5 rating) and average rating report |
| Search & Tracking | Parameterised search of customers, products (price range, supplier), orders, shipments, warehouses, inventory; track by tracking number |
| SQL Analytics Lab | 12 prewritten read-only queries (SELECT/WHERE/ORDER BY, aggregates, GROUP BY/HAVING, INNER and LEFT JOIN, subqueries, view, low stock, history, payments) executed live, with SQL, result and explanation |
| Database Information | Live tables, columns, foreign keys, CHECK constraints and an ER diagram from `information_schema` |

### Order lifecycle (the rule set implemented)

1. **Place order** - one transaction writes `ORDERS`, `ORDER_ITEM`, deducts stock, creates a `Packed` `SHIPMENT`
   from the chosen warehouse and (optionally) the `PAYMENT` record. Any failure rolls everything back.
   Status = `Processing` if the payment is Completed, otherwise `Placed`.
2. **Stock is deducted exactly once** (when the first shipment record exists). Editing items moves stock by the
   difference only; extra (split) shipments never deduct again; cancelling restores stock once.
3. **Dispatch** (carrier + tracking number + date) -> order `Shipped`. **Record delivery as Delivered** -> shipment and
   order `Delivered`.
4. **Cancel** (only while Placed/Processing and not dispatched) restores stock, cancels the shipment, marks the payment
   Refunded (if it was Completed) or Failed (if it was Pending). Payments are database records only.
5. Only **cancelled** orders can be deleted; paid, dispatched or delivered orders are protected.

## Project structure

```text
E-SCIM/
├── app.py                      Streamlit entry point (header, sidebar navigation, connection check)
├── requirements.txt  .env.example  .gitignore  pytest.ini
├── config/settings.py          reads .env (no secrets in code)
├── database/
│   ├── connection.py           parameterised query/execute/transaction helpers, friendly connection errors
│   ├── errors.py               exception types + MySQL error translation
│   ├── setup_db.py             create / seed / reset tool  (python -m database.setup_db)
│   ├── schema.sql  views.sql  seed.sql  queries.sql  reset_demo.sql
│   └── migrate_existing.sql    upgrades an existing Review-2 database in place
├── services/                   business logic (no Streamlit code)
│   ├── validators.py           input validation
│   ├── base.py  entities.py    generic CRUD engine + entity definitions (customers, products, suppliers, ...)
│   ├── rules.py                return / refund / review rules
│   ├── inventory_service.py    stock locking, adjustment, low stock
│   ├── order_service.py        order workflow and lifecycle
│   ├── payment_service.py  shipment_service.py
│   ├── search_service.py       joined searches and tracking
│   └── reporting_service.py    dashboard metrics + SQL Lab catalogue (generates queries.sql)
├── ui/                         shared widgets (components.py, crud.py, styles.py)
├── views/                      one module per sidebar section (named views/ because Streamlit reserves pages/)
├── tests/                      pytest suite (7 modules) + fixtures
├── docs/                       audit.md, final_project_report.md, test_report.md, demo_script.md,
│                               windows_setup.md, screenshots/
└── presentation/final_presentation_outline.md
```

Rationale for deviations from the suggested tree (`views/` instead of `pages/`, one generic CRUD engine instead of
separate customer/product services): see [docs/audit.md](docs/audit.md) section 7.

## Database scripts

| File | Purpose | Re-run safe? |
|---|---|---|
| `schema.sql` | 16 tables (13 from Review 2 + RETURNS, REFUND, REVIEW) | Yes (`IF NOT EXISTS`) |
| `views.sql` | `Active_Shipment_Tracking` | Yes (`CREATE OR REPLACE`) |
| `seed.sql` | Demo data (Review-2 rows + extras) | Yes - no duplicates, never overwrites your edits |
| `queries.sql` | The 12 SQL Lab queries (generated from the app's catalogue) | Read-only |
| `reset_demo.sql` | **Deletes all rows** to restore the demo | Only on the demo DB |
| `migrate_existing.sql` | Upgrade an existing Review-2 DB | **Run once** |

`python -m database.setup_db --reset` asks you to type the database name before deleting anything.

## Security and integrity notes

* Every SQL statement uses bound parameters; table/column names come from code constants, never from user input.
* Credentials live in `.env` (ignored by git); `.env.example` holds placeholders; error messages never show the password.
* Foreign-key checks are never disabled by the application (the one-off migration script switches them off only
  around a type-preserving `ALTER` and switches them back on).
* The SQL Analytics Lab runs only the fixed, read-only statements in the catalogue; there is deliberately no free
  SQL console.
* Deleting a record that other records reference is refused with an explanation (no silent cascades).

## Documents

* [docs/final_project_report.md](docs/final_project_report.md) - final report
* [docs/test_report.md](docs/test_report.md) - test plan and **actual** results
* [docs/demo_script.md](docs/demo_script.md) - 8-10 minute live demonstration
* [presentation/final_presentation_outline.md](presentation/final_presentation_outline.md) - 15-slide outline
* [docs/audit.md](docs/audit.md) - how Review 1 / Review 2 were reconciled
