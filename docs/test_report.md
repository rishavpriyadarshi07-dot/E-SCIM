# Test plan and test report

## 1. Environment in which the tests were actually executed

| Item | Value |
|---|---|
| Database server | MySQL **8.0.46** (Ubuntu build), local, TCP 127.0.0.1:3306 |
| Python / pytest | 3.13.16 / 9.1.1 |
| Streamlit / driver | 1.66.0 / mysql-connector-python (current release) |
| Result | **148 passed, 0 failed, 0 skipped** in 170 s |
| Raw output | `docs/test_run_output.txt` (one line per test) |

**Not yet executed on your Windows laptop.** The same suite must be run there (`python -m pytest`); the results above
are from the Linux environment in which the project was built. Behaviour is expected to be identical because only
standard MySQL 8 features are used, but that is unverified until you run it.

## 2. Isolation

`tests/conftest.py` forces `DB_NAME` to `retail_system_test`, refuses to run if that name does not end in `_test`
or equals the real database, and resets the test database to `seed.sql` before **every** test. The real demo
database was checked after the runs (still 7 orders / 6 customers / 929 units) - the tests never touched it.
`drop_database()` also refuses any name not ending in `_test`.

## 3. Required test cases

| # | Required test | Expected | Test(s) | Result |
|---|---|---|---|---|
| T01 | Add a valid customer | Row inserted | `test_crud::test_add_valid_customer_is_inserted`, `test_ui_flows::test_add_customer_through_the_form_writes_to_mysql` | PASS |
| T02 | Customer with missing required fields | Validation error | `test_validation::test_missing_required_customer_fields_rejected`, UI `test_form_shows_validation_and_duplicate_errors` | PASS |
| T03 | Duplicate unique email | Rejected | `test_validation::test_duplicate_email_rejected_case_insensitively`, `test_crud::test_update_to_someone_elses_email_rejected` | PASS |
| T04 | Add a valid product | Appears in retrieval | `test_crud::test_add_valid_product_appears_in_retrieval` | PASS |
| T05 | Update an existing product | Values persist | `test_crud::test_update_product_persists` | PASS |
| T06 | Delete an independent record | Deleted | `test_crud::test_delete_independent_record` | PASS |
| T07 | Delete a referenced parent | Rejected | `test_crud::test_delete_referenced_parent_is_rejected`, `test_database_itself_rejects_parent_delete`, UI `test_delete_referenced_customer_is_blocked_in_ui` | PASS |
| T08 | Search an existing order | Returned | `test_orders::test_search_existing_order` | PASS |
| T09 | Search a nonexistent order | Clear empty result | `test_orders::test_search_nonexistent_order_returns_empty`, UI `test_search_for_missing_order_shows_empty_state` | PASS |
| T10 | Negative product price | Validation error | `test_validation::test_negative_or_zero_product_price_rejected`, UI `test_negative_product_price_shows_message` | PASS |
| T11 | Order with valid items | Order + items committed | `test_orders::test_place_valid_order_commits_everything`, UI `test_place_order_through_the_workflow` | PASS |
| T12 | Order with insufficient stock | Fails, no partial writes | `test_orders::test_insufficient_stock_fails_with_no_partial_writes`, `test_product_not_stocked_in_warehouse_rejected` | PASS |
| T13 | Forced error mid-transaction | All writes rolled back | `test_transactions::test_forced_error_at_each_step_rolls_back_everything` (4 failure points), `test_failure_after_all_writes_still_rolls_back` | PASS |
| T14 | Aggregate query | Real MySQL result | `test_queries::test_aggregate_query_returns_real_mysql_values` | PASS |
| T15 | Multi-table JOIN | Correct connected rows | `test_queries::test_multi_table_join_connects_customer_order_item_product`, `test_left_join_keeps_shipments_without_delivery` | PASS |
| T16 | Low-stock query | Only qualifying rows | `test_queries::test_low_stock_query_only_qualifying_rows`, `test_low_stock_boundary_equal_is_not_low` | PASS |
| T17 | Invalid DB credentials | Clear connection error | `test_setup_scripts::test_invalid_credentials_give_clear_error` (password never echoed), `test_unreachable_server_gives_clear_error`, UI `test_app_with_bad_credentials_shows_clear_message` | PASS |

## 4. Additional tests (beyond the required list)

Business rules: stock restored exactly once on cancel; item edits move stock by the difference only; paid orders
locked; extra shipments never re-deduct; only cancelled orders deletable; payment status transitions;
delivery syncs order status; return/refund/review rules. Concurrency: three simultaneous buyers of 8 units -
exactly one succeeds. Database scripts: seed re-run creates no duplicates and keeps user edits; reset restores the demo
data; foreign-key checks stay on; **migration of a database created from the original Review-2 DDL keeps all
rows and activates the new constraints**. Security: hostile search text (`'; DROP TABLE ...`) and `%` wildcards are
harmless. Reports: all 12 SQL Lab queries run, are read-only, and `queries.sql` is in sync with the app. UI: all 13
pages render without exceptions; forms, confirmation checkbox, order workflow, SQL Lab parameters, tracking and
stock adjustment work through real clicks (Streamlit `AppTest`).

## 5. Results by module

| Module | Tests | Passed |
|---|---|---|
| `test_validation.py` | 30 | 30 |
| `test_crud.py` | 20 | 20 |
| `test_orders.py` | 22 | 22 |
| `test_transactions.py` | 8 | 8 |
| `test_queries.py` | 27 | 27 |
| `test_setup_scripts.py` | 12 | 12 |
| `test_ui_flows.py` | 29 | 29 |
| **Total** | **148** | **148** |

## 6. Defects found and fixed during testing

* A missing database for a MySQL user without privileges returned error 1044 and a vague message; the message
  now covers both "does not exist" and "no permission" (found by `test_missing_database_gives_clear_error`).
* The Review-2 tables could not be altered to `AUTO_INCREMENT` while foreign keys referenced them (MySQL error
  1833). `migrate_existing.sql` now disables foreign-key checks only around those type-preserving ALTERs and
  re-enables them (verified by test).

## 7. Limits of the testing (what is NOT verified)

* Not run on Windows or with MySQL Workbench.
* Browser-level behaviour (visual layout) was checked with real screenshots of the running app in a headless
  Chromium (`docs/screenshots/`), not with an automated visual test; the UI tests use Streamlit's in-process runner.
* No load/performance testing; the app opens one short-lived connection per call, which is adequate for a demo.

## 8. How to reproduce

```powershell
python -m pytest -o addopts="" -v          # full verbose listing
python -m pytest tests\test_transactions.py -v
```
