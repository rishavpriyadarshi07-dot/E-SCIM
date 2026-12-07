# E-SCIM — E-Commerce Supply Chain & Order Management System

[![CI](https://github.com/rishavpriyadarshi07-dot/E-SCIM/actions/workflows/ci.yml/badge.svg)](https://github.com/rishavpriyadarshi07-dot/E-SCIM/actions/workflows/ci.yml)
![Python](https://img.shields.io/badge/Python-3.10%2B-3776AB?logo=python&logoColor=white)
![MySQL](https://img.shields.io/badge/MySQL-8.0-4479A1?logo=mysql&logoColor=white)
![Streamlit](https://img.shields.io/badge/Streamlit-1.40%2B-FF4B4B?logo=streamlit&logoColor=white)
![License: MIT](https://img.shields.io/badge/License-MIT-0E9F9A)

**E-SCIM** is a full-stack, database-backed **E-Commerce Supply Chain & Order Management System** built with **Python**, **Streamlit**, and **MySQL 8.0**. It models an end-to-end retail supply chain across **16 normalized relational tables** and the `Active_Shipment_Tracking` SQL view—featuring ACID order transactions, warehouse stock locking, role-separated CRUD modules, a live SQL Analytics Lab, and an isolated automated `pytest` suite.

---

## Visual Preview

<table>
  <tr>
    <td align="center"><b>Live KPI Dashboard</b><br><img src="docs/screenshots/01_dashboard.png" alt="Live KPI Dashboard" width="100%"/></td>
    <td align="center"><b>Guided Transactional Order Workflow</b><br><img src="docs/screenshots/04_new_order_workflow.png" alt="Order Workflow" width="100%"/></td>
  </tr>
  <tr>
    <td align="center"><b>SQL Analytics Lab (Multi-table JOIN)</b><br><img src="docs/screenshots/07_sql_lab_q4_join.png" alt="SQL Analytics Lab" width="100%"/></td>
    <td align="center"><b>Live Schema & ER Diagram Inspector</b><br><img src="docs/screenshots/09_er_diagram.png" alt="ER Diagram" width="100%"/></td>
  </tr>
</table>

> Additional screenshots (customer browsing, low-stock reporting, shipment tracking, and joined order views) are available in [`docs/screenshots/`](docs/screenshots/).

---

## Engineering Highlights

- **ACID Order & Inventory Transactions:** Placing an order executes inside a single MySQL transaction (`database/connection.py`) that writes `ORDERS` and `ORDER_ITEM`, verifies and deducts warehouse `INVENTORY`, creates a `Packed` `SHIPMENT`, and optionally logs a `PAYMENT`—rolling back atomically on any validation error, stock shortfall, or failure.
- **Idempotent Stock & Lifecycle Rules:** Stock is deducted exactly once when an order's initial shipment is created. Order edits adjust inventory by the quantity delta only; cancellations restore stock once; paid, dispatched, or delivered orders cannot be deleted.
- **SQL-Injection-Safe Data Layer:** Every query binds parameters (`%s` / `%(name)s`). Table and column names in the generic CRUD engine (`services/base.py`, `services/entities.py`) come strictly from code-defined constants.
- **Database Introspection & Analytics:** Live inspection of `information_schema` (tables, columns, foreign keys, `CHECK` constraints) alongside a 12-query read-only **SQL Analytics Lab** (`services/reporting_service.py`) covering aggregations, `GROUP BY`/`HAVING`, `INNER`/`LEFT JOIN`, subqueries, and SQL views.
- **Isolated Automated Test Suite:** Tests (`tests/`) automatically redirect `DB_NAME` to an isolated `retail_system_test` database, re-seeding before every test so live data is never modified. Verified in CI against MySQL 8.0 via GitHub Actions.

---

## Architecture

```mermaid
flowchart LR
    UI["Streamlit Views (views/)"] --> Widgets["Shared UI & CRUD Widgets (ui/)"]
    Widgets --> Services["Business & Transaction Services (services/)"]
    Services --> DB["Parameterized DB & Tx Helpers (database/)"]
    DB --> MySQL[("MySQL 8.0 (16 Tables + View)")]
```

- **`views/`** — 13 interactive Streamlit modules (Dashboard, Customers, Products, Suppliers, Inventory, Orders, Payments, Shipments, Returns & Refunds, Reviews, Search & Tracking, SQL Analytics Lab, Database Info).
- **`ui/`** — Reusable tables, status badges, paginators, two-step delete confirmations, and generic CRUD form builders.
- **`services/`** — Pure Python business logic decoupled from Streamlit (input validation, transactional order workflows, inventory locking, return/refund rules, search, and reporting).
- **`database/`** — Connection pooling/error translation, schema DDL, views, seed data, migration script, and standalone CLI setup tool.

---

## Core Modules

| Module | Capabilities |
|---|---|
| **Dashboard** | 10 live MySQL KPIs, 6 charts (orders, warehouse stock, categories, payments), low-stock alerts, recent orders |
| **Customers** | Search, sort, paginate, inspect customer order history, validated CRUD |
| **Products & Categories** | Category/seller filtering, positive-price validation, CRUD |
| **Sellers & Suppliers** | Seller/supplier management and M:N supplier–product linking |
| **Warehouses & Inventory** | Warehouse CRUD, validated stock adjustments, low-stock threshold reporting |
| **Orders & Order Items** | Single-transaction order placement, item editing with delta stock updates, cancellation & lifecycle guards |
| **Payments** | Payment record logging, status transitions, delete protection rules |
| **Shipments & Deliveries** | Dispatch tracking, delivery recording, live `Active_Shipment_Tracking` SQL view |
| **Returns & Refunds** | Delivered-item verification and refund amount validation (`refund <= item value`) |
| **Product Reviews** | Verified-purchase enforcement (`1–5` rating) and average rating aggregation |
| **Search & Tracking** | Parameterized multi-entity search and live tracking lookup by tracking number |
| **SQL Analytics Lab** | 12 live parameterized SQL queries with SQL source, output, and explanation |
| **Database Information** | Live `information_schema` explorer for tables, FKs, `CHECK` constraints, and ER diagram |

---

## Quick Start

### Prerequisites
- Python **3.10+**
- Running **MySQL 8.0** server

### Setup & Run (Windows PowerShell)

```powershell
git clone https://github.com/rishavpriyadarshi07-dot/E-SCIM.git
cd E-SCIM

python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt

copy .env.example .env          # Edit .env with your MySQL DB_USER and DB_PASSWORD
python -m database.setup_db     # Creates `retail_system`, tables, view, and demo seed data (re-run safe)
streamlit run app.py
```

*(On macOS/Linux, activate the virtual environment with `source .venv/bin/activate` and use `cp .env.example .env`.)*

### Run Automated Tests

Tests automatically isolate themselves inside `retail_system_test` and never modify `retail_system`:

```powershell
python -m pytest
```

To reset the demo database back to its initial seed state:

```powershell
python -m database.setup_db --reset
```

---

## Project Structure

```text
E-SCIM/
├── app.py                      # Streamlit entry point, navigation & DB health check
├── config/settings.py          # Environment-driven DB configuration (.env)
├── database/
│   ├── connection.py           # Parameterized query/execute/transaction context manager
│   ├── errors.py               # MySQL error code translation into user-friendly exceptions
│   ├── setup_db.py             # CLI setup / seed / reset runner
│   ├── schema.sql              # 16 normalized tables with FK & CHECK constraints
│   ├── views.sql               # Active_Shipment_Tracking SQL view
│   ├── seed.sql                # Re-runnable demo dataset
│   ├── queries.sql             # Generated SQL Analytics Lab query reference
│   ├── reset_demo.sql          # Demo reset script
│   └── migrate_existing.sql    # In-place schema migration script
├── services/                   # Business logic & transaction layer (no Streamlit dependency)
├── ui/                         # Shared Streamlit widgets, styling & CRUD helpers
├── views/                      # Sidebar views
├── tests/                      # 7 pytest modules + test fixtures
├── docs/                       # Reports, setup guide, audit, demo script & screenshots
└── .github/workflows/ci.yml    # GitHub Actions CI running pytest against MySQL 8.0
```

---

## Documentation

- [Windows Setup Guide](docs/windows_setup.md)
- [Final Project Report](docs/final_project_report.md)
- [Test Plan & Test Report](docs/test_report.md)
- [Schema & Review Audit](docs/audit.md)
- [Live Demo Script](docs/demo_script.md)
- [Presentation Outline](presentation/final_presentation_outline.md)

---

## Authors & License

Built by **Rishav Priyadarshi** and **Maanya Pankil Patel** as a Database Management Systems (DBMS) engineering project.  
Released under the [MIT License](LICENSE).
