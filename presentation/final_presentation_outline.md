# Final presentation outline (15 slides, about 10-12 minutes + live demo)

Screenshots are real captures of the running application in `docs/screenshots/`. Re-capture on your own laptop
if you want the Windows look; never use a screenshot of a feature you have not run.

| # | Slide | Content | Visual |
|---|---|---|---|
| 1 | Title and team | E-SCIM - E-Commerce Supply Chain & Intelligent Order Management System; Rishav Priyadarshi 25BCE2026, Maanya Pankil Patel 25BCE2021; DBMS; 26 Oct 2026 | - |
| 2 | Problem statement | Data scattered across spreadsheets/apps: no multi-warehouse stock view, slow order and shipment tracking, redundancy and inconsistency (Review 1) | - |
| 3 | Objectives | Centralised database; manage customers, sellers, suppliers, products; stock across warehouses; full order lifecycle; payments/shipments/deliveries; integrity with PK/FK; foundation for analytics | - |
| 4 | Proposed system and architecture | Streamlit UI -> Python services (validation, business rules) -> mysql-connector -> MySQL 8. Flow Customer -> Orders -> Order_Item -> Product -> Inventory -> Warehouse; Orders -> Payment, Shipment -> Delivery | architecture diagram (draw: 4 boxes) |
| 5 | ER diagram | 13 entities + Returns/Refund/Review; cardinalities (1:M, 1:1, M:N) | ER diagram from Review 1; or `docs/screenshots/09_er_diagram.png` (live, generated from MySQL) |
| 6 | Relational schema and constraints | PKs/FKs, UNIQUE (email, tracking number), CHECK (price > 0, stock >= 0, status lists, subtotal = qty x price), ON DELETE rules | table of constraints (`Database Information -> CHECK constraints` screenshot) |
| 7 | Technology stack | MySQL 8.0, Python, Streamlit, mysql-connector-python, pandas, pytest | logos/list |
| 8 | Application dashboard | 10 live KPIs, charts, low stock, recent orders | `01_dashboard.png` |
| 9 | CRUD demonstration | Add/edit/delete with dropdowns from MySQL; validation and FK/UNIQUE messages; delete protection | `02_customers_browse.png` + a screenshot of an error message (take during rehearsal, step 12 of the demo) |
| 10 | Search and order workflow | Parameterised search; order = one transaction (order, items, stock, shipment, payment) | `04_new_order_workflow.png`, `05_order_details_joined.png`, `10_track_shipment.png` |
| 11 | Important SQL queries | Aggregates, GROUP BY/HAVING, 4-table JOIN, LEFT JOIN, subquery, view | `07_sql_lab_q4_join.png`, `08_sql_lab_q3_group_having.png`, `06_active_shipment_view.png` |
| 12 | Inventory and low-stock reporting | `Quantity < Reorder_Level`; validated stock adjustment; dashboard updates | `03_low_stock_report.png` |
| 13 | Testing and validation | 148 automated tests passed (MySQL 8.0.46): CRUD, validation, transactions + forced rollback, concurrency, migration, queries, UI | `docs/test_run_output.txt` tail; table from `docs/test_report.md` |
| 14 | Results and limitations | Everything above works on real MySQL. Limits: payments are records only; no authentication/roles; single local user; no forecasting; tested on Linux build environment, Windows run to be confirmed | - |
| 15 | Conclusion and future scope | Delivered a working, integrity-safe order management system. Future (NOT implemented): demand forecasting, automated replenishment, shipment-delay prediction, payment gateway, user roles, real-time stock sync | - |

## Live demo
After slide 14 switch to the app and follow `docs/demo_script.md` (9 minutes), or run it before slide 8 and use slides
8-12 as backup if the laptop or MySQL misbehaves.

## Speaker split suggestion
Rishav: slides 1-4, 8-9, 13-14. Maanya: slides 5-7, 10-12, 15 (adjust freely).
