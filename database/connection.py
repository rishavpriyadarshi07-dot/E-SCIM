"""MySQL connectivity helpers.

* :func:`query`        - run a SELECT and return a list of dict rows.
* :func:`execute`      - run one INSERT/UPDATE/DELETE and commit.
* :func:`transaction`  - context manager for multi-statement work: commits on
  success, rolls back if *anything* raises.

All statements use parameter placeholders (``%s``); user text is never
concatenated into SQL. A new short-lived connection is opened per call, which
is simple and plenty fast for a local demonstration application.
"""
from __future__ import annotations

from contextlib import contextmanager
from typing import Any, Iterator, Sequence

import mysql.connector
from mysql.connector import errors as mysql_errors

from config.settings import DbSettings, get_db_settings
from database.errors import AppError, DatabaseConnectionError, translate_db_error

Params = Sequence[Any] | dict[str, Any] | None


def connect(database: str | None = None, *, autocommit: bool = True,
            settings: DbSettings | None = None):
    """Open a MySQL connection or raise :class:`DatabaseConnectionError`.

    ``database=""`` connects to the server without selecting a schema.
    """
    cfg = settings or get_db_settings()
    if cfg.port <= 0 or cfg.port > 65535:
        raise DatabaseConnectionError("DB_PORT in .env is not a valid port number.")
    db_name = cfg.database if database is None else database
    kwargs: dict[str, Any] = dict(
        host=cfg.host, port=cfg.port, user=cfg.user, password=cfg.password,
        charset="utf8mb4", connection_timeout=5, autocommit=autocommit,
    )
    if db_name:
        kwargs["database"] = db_name
    try:
        return mysql.connector.connect(**kwargs)
    except mysql_errors.Error as exc:
        errno = getattr(exc, "errno", None)
        if errno == 1045:
            msg = (f"MySQL rejected the user name or password for '{cfg.user}'. "
                   "Check DB_USER and DB_PASSWORD in your .env file.")
        elif errno in (1049, 1044):
            msg = (f"Database '{db_name}' does not exist, or user '{cfg.user}' has no permission to use it. "
                   "Create it first with `python -m database.setup_db` (see README).")
        elif errno in (2003, 2002, 2005, 2013):
            msg = (f"Cannot reach MySQL at {cfg.host}:{cfg.port}. Make sure the "
                   "MySQL server is running and DB_HOST / DB_PORT are correct.")
        else:
            msg = "Could not connect to the MySQL database. Check the settings in .env."
        error = DatabaseConnectionError(msg)
        error.__cause__ = exc
        raise error from None
    except (ValueError, TypeError) as exc:  # bad port etc.
        error = DatabaseConnectionError("The database settings in .env are invalid.")
        error.__cause__ = exc
        raise error from None


def query(sql: str, params: Params = None, *, database: str | None = None) -> list[dict[str, Any]]:
    """Run a read-only statement and return all rows as dictionaries."""
    conn = connect(database)
    try:
        cur = conn.cursor(dictionary=True)
        try:
            cur.execute(sql, params)
            return cur.fetchall()
        finally:
            cur.close()
    except mysql_errors.Error as exc:
        raise translate_db_error(exc) from exc
    finally:
        conn.close()


def query_one(sql: str, params: Params = None) -> dict[str, Any] | None:
    rows = query(sql, params)
    return rows[0] if rows else None


def scalar(sql: str, params: Params = None) -> Any:
    row = query_one(sql, params)
    return next(iter(row.values())) if row else None


def execute(sql: str, params: Params = None) -> tuple[int, int]:
    """Run one write statement, commit, and return ``(rowcount, lastrowid)``."""
    conn = connect(autocommit=False)
    try:
        cur = conn.cursor()
        try:
            cur.execute(sql, params)
            conn.commit()
            return cur.rowcount, cur.lastrowid or 0
        finally:
            cur.close()
    except mysql_errors.Error as exc:
        conn.rollback()
        raise translate_db_error(exc) from exc
    finally:
        conn.close()


@contextmanager
def transaction() -> Iterator["Tx"]:
    """All-or-nothing unit of work.

    Usage::

        with transaction() as tx:
            tx.execute("INSERT ...", params)
            rows = tx.query("SELECT ... FOR UPDATE", params)

    Leaving the block normally commits. *Any* exception (database error,
    business-rule error or a bug) triggers a ROLLBACK and is re-raised, so a
    half-finished order can never be stored.
    """
    conn = connect(autocommit=False)
    tx = Tx(conn)
    try:
        yield tx
        conn.commit()
    except BaseException as exc:
        try:
            conn.rollback()
        except mysql_errors.Error:
            pass
        if isinstance(exc, mysql_errors.Error):
            raise translate_db_error(exc) from exc
        raise
    finally:
        conn.close()


class Tx:
    """Thin wrapper around a connection that is inside a transaction."""

    def __init__(self, conn):
        self._conn = conn

    def query(self, sql: str, params: Params = None) -> list[dict[str, Any]]:
        cur = self._conn.cursor(dictionary=True)
        try:
            cur.execute(sql, params)
            return cur.fetchall()
        finally:
            cur.close()

    def query_one(self, sql: str, params: Params = None) -> dict[str, Any] | None:
        rows = self.query(sql, params)
        return rows[0] if rows else None

    def execute(self, sql: str, params: Params = None) -> tuple[int, int]:
        cur = self._conn.cursor()
        try:
            cur.execute(sql, params)
            return cur.rowcount, cur.lastrowid or 0
        finally:
            cur.close()


def check_connection() -> dict[str, Any]:
    """Return basic server information (used by the app start-up check)."""
    row = query("SELECT VERSION() AS version, DATABASE() AS db")[0]
    return {"version": row["version"], "database": row["db"]}


__all__ = [
    "AppError", "DatabaseConnectionError", "connect", "query", "query_one",
    "scalar", "execute", "transaction", "Tx", "check_connection",
]
