"""Database scripts: idempotent seeding, safe reset, in-place migration, bad credentials."""
from pathlib import Path

import pytest

from config import settings
from database import connection, setup_db
from database.connection import connect, query, scalar
from database.errors import DatabaseConnectionError

FIXTURE = Path(__file__).parent / "fixtures" / "review2_original_schema.sql"
MIG_DB = settings.get_test_db_name().replace("_test", "_mig_test")


def test_seed_is_rerun_safe(count):
    before = count("ORDERS"), count("CUSTOMER"), count("PAYMENT")
    setup_db.run_script(setup_db.SEED, settings.get_test_db_name())
    setup_db.run_script(setup_db.SCHEMA, settings.get_test_db_name())
    setup_db.run_script(setup_db.VIEWS, settings.get_test_db_name())
    assert (count("ORDERS"), count("CUSTOMER"), count("PAYMENT")) == before


def test_seed_does_not_overwrite_user_edits():
    from services import entities as E
    E.customers.update(1, {"Name": "Edited Name", "Email": "aarav@email.com"})
    setup_db.run_script(setup_db.SEED, settings.get_test_db_name())
    assert E.customers.get(1)["Name"] == "Edited Name"


def test_reset_restores_demo_state(count):
    from services import entities as E
    E.customers.create({"Name": "Extra", "Email": "extra@x.com"})
    setup_db.run_script(setup_db.RESET, settings.get_test_db_name())
    assert count("CUSTOMER") == 0
    setup_db.run_script(setup_db.SEED, settings.get_test_db_name())
    assert count("CUSTOMER") == 6 and count("ORDERS") == 7


def test_foreign_keys_remain_enabled():
    assert scalar("SELECT @@foreign_key_checks") == 1


def test_all_expected_tables_and_view_exist():
    names = {r["TABLE_NAME"].upper() for r in query(
        "SELECT TABLE_NAME FROM information_schema.TABLES WHERE TABLE_SCHEMA = DATABASE()")}
    assert {"CUSTOMER", "SELLER", "CATEGORY", "SUPPLIER", "WAREHOUSE", "PRODUCT", "SUPPLIER_PRODUCT", "INVENTORY",
            "ORDERS", "ORDER_ITEM", "PAYMENT", "SHIPMENT", "DELIVERY", "RETURNS", "REFUND", "REVIEW",
            "ACTIVE_SHIPMENT_TRACKING"} <= names


def test_migration_upgrades_a_review2_database_without_losing_rows():
    setup_db.drop_database(MIG_DB)
    setup_db.create_database(MIG_DB)
    try:
        setup_db.run_script(FIXTURE, MIG_DB)             # the original Review-2 DDL
        setup_db.run_script(setup_db.SCHEMA, MIG_DB)     # adds only the 3 missing tables
        setup_db.run_script(setup_db.SEED, MIG_DB)       # populate the OLD tables
        old_orders = scalar_in(MIG_DB, "SELECT COUNT(*) FROM ORDERS")
        setup_db.run_script(setup_db.MIGRATE, MIG_DB)
        assert scalar_in(MIG_DB, "SELECT COUNT(*) FROM ORDERS") == old_orders == 7
        assert scalar_in(MIG_DB, "SELECT COUNT(*) FROM CUSTOMER") == 6
        extra = scalar_in(MIG_DB, "SELECT EXTRA FROM information_schema.COLUMNS WHERE TABLE_SCHEMA = DATABASE() "
                                  "AND TABLE_NAME = 'CUSTOMER' AND COLUMN_NAME = 'Customer_ID'")
        assert "auto_increment" in extra
        assert scalar_in(MIG_DB, "SELECT @@foreign_key_checks") == 1
        # the new rules are active on the migrated database
        for bad in ("INSERT INTO ORDERS (Customer_ID, Order_Date, Order_Status, Total_Amount) "
                    "VALUES (1, '2026-10-01', 'Bogus', 1)",
                    "INSERT INTO INVENTORY (Warehouse_ID, Product_ID, Quantity_Available, Reorder_Level) VALUES (1, 101, 1, 1)"):
            conn = connect(MIG_DB)
            cur = conn.cursor()
            with pytest.raises(Exception):
                cur.execute(bad)
            conn.close()
    finally:
        setup_db.drop_database(MIG_DB)


def scalar_in(db, sql):
    conn = connect(db)
    try:
        cur = conn.cursor()
        cur.execute(sql)
        return cur.fetchone()[0]
    finally:
        conn.close()


def test_invalid_credentials_give_clear_error(monkeypatch):
    monkeypatch.setenv("DB_PASSWORD", "definitely-wrong-password")
    with pytest.raises(DatabaseConnectionError) as exc:
        connection.check_connection()
    msg = str(exc.value)
    assert "password" in msg.lower() and "definitely-wrong-password" not in msg


def test_unreachable_server_gives_clear_error(monkeypatch):
    monkeypatch.setenv("DB_PORT", "3999")
    with pytest.raises(DatabaseConnectionError, match="Cannot reach MySQL"):
        connection.check_connection()


def test_invalid_port_setting(monkeypatch):
    monkeypatch.setenv("DB_PORT", "abc")
    with pytest.raises(DatabaseConnectionError, match="DB_PORT"):
        connection.check_connection()


def test_missing_database_gives_clear_error(monkeypatch):
    monkeypatch.setenv("DB_NAME", "no_such_db_test")
    with pytest.raises(DatabaseConnectionError, match="does not exist"):
        connection.check_connection()


def test_drop_database_refuses_non_test_names():
    from database.errors import AppError
    with pytest.raises(AppError):
        setup_db.drop_database("retail_system")


def test_split_statements_handles_quotes_and_comments():
    sql = "-- c\nINSERT INTO t VALUES ('a;b', \"c;d\"); /* x; */ SELECT 1; # tail\nSELECT 'it''s';"
    assert setup_db.split_statements(sql) == ["INSERT INTO t VALUES ('a;b', \"c;d\")", "SELECT 1", "SELECT 'it''s'"]
