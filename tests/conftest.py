"""Shared pytest fixtures.

SAFETY: tests NEVER touch the real project database. At import time the
environment variable DB_NAME is pointed at an isolated test database
(default ``retail_system_test``) which is created if missing and reset to
the seed data before every test. The suite refuses to run if the test
database name does not end in ``_test`` or equals the real DB_NAME.

Needs a running MySQL 8 and a user allowed to CREATE DATABASE (see README).
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from config import settings  # noqa: E402  (loads .env)

REAL_DB = os.getenv("DB_NAME", settings.DEFAULT_DB_NAME)
TEST_DB = settings.get_test_db_name()
if not TEST_DB.endswith("_test") or TEST_DB == REAL_DB:
    raise RuntimeError(f"Refusing to run tests: TEST_DB_NAME '{TEST_DB}' must end with '_test' "
                       f"and differ from DB_NAME '{REAL_DB}'.")
os.environ["DB_NAME"] = TEST_DB      # everything below talks to the test database only

from database import setup_db  # noqa: E402
from database.connection import query, scalar  # noqa: E402
from database.errors import DatabaseConnectionError  # noqa: E402


def pytest_sessionstart(session):
    try:
        setup_db.setup(TEST_DB)
    except DatabaseConnectionError as exc:
        pytest.exit(f"MySQL is not reachable for the tests: {exc}", returncode=2)


@pytest.fixture(autouse=True)
def fresh_demo_data():
    """Reset the TEST database to the seed data before every test."""
    setup_db.run_script(setup_db.RESET, TEST_DB)
    setup_db.run_script(setup_db.SEED, TEST_DB)
    yield


@pytest.fixture
def count():
    """count('ORDERS') -> number of rows in a table of the test database."""
    return lambda table, where="1=1", params=None: int(scalar(f"SELECT COUNT(*) FROM {table} WHERE {where}", params))


@pytest.fixture
def stock():
    """stock(warehouse_id, product_id) -> quantity on hand."""
    return lambda wh, prod: int(scalar(
        "SELECT Quantity_Available FROM INVENTORY WHERE Warehouse_ID = %s AND Product_ID = %s", (wh, prod)))


@pytest.fixture
def snapshot():
    """Row counts of every table + total stock, to prove 'nothing was written'."""
    def take():
        names = ["CUSTOMER", "PRODUCT", "ORDERS", "ORDER_ITEM", "PAYMENT", "SHIPMENT", "DELIVERY", "INVENTORY"]
        data = {n: int(scalar(f"SELECT COUNT(*) FROM {n}")) for n in names}
        data["stock"] = [(r["Inventory_ID"], r["Quantity_Available"]) for r in query(
            "SELECT Inventory_ID, Quantity_Available FROM INVENTORY ORDER BY Inventory_ID")]
        return data
    return take
