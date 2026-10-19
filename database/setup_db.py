"""Create / seed / reset the E-SCIM database without needing the ``mysql`` CLI.

Usage (from the project folder)::

    python -m database.setup_db                 # schema + views + seed  (safe to re-run)
    python -m database.setup_db --reset         # DELETE all rows, then re-seed the demo data
    python -m database.setup_db --db my_demo    # use another database name

The target database name comes from ``--db`` or ``DB_NAME`` in ``.env``. The
SQL files contain ``CREATE DATABASE`` / ``USE retail_system`` lines for people
who pipe them into the mysql client; this tool skips those lines and applies
the statements to the chosen database instead.
"""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

from config.settings import DATABASE_DIR, get_db_settings
from database.connection import connect
from database.errors import AppError

SCHEMA = DATABASE_DIR / "schema.sql"
VIEWS = DATABASE_DIR / "views.sql"
SEED = DATABASE_DIR / "seed.sql"
RESET = DATABASE_DIR / "reset_demo.sql"
MIGRATE = DATABASE_DIR / "migrate_existing.sql"


def split_statements(sql: str) -> list[str]:
    """Split a SQL script into statements.

    Understands ``'..'``, ``".."`` and back-tick quoting, ``-- ``/``#`` line
    comments and ``/* */`` block comments. Good enough for the plain DDL/DML
    in this project (no stored programs / DELIMITER blocks).
    """
    statements: list[str] = []
    buf: list[str] = []
    i, n = 0, len(sql)
    quote: str | None = None
    while i < n:
        ch = sql[i]
        nxt = sql[i + 1] if i + 1 < n else ""
        if quote:
            buf.append(ch)
            if ch == "\\" and quote != "`" and nxt:
                buf.append(nxt)
                i += 1
            elif ch == quote:
                if nxt == quote:          # doubled quote = escaped quote
                    buf.append(nxt)
                    i += 1
                else:
                    quote = None
        elif ch in ("'", '"', "`"):
            quote = ch
            buf.append(ch)
        elif ch == "-" and nxt == "-" and (sql[i + 2:i + 3] in (" ", "\t", "\n", "\r", "")):
            while i < n and sql[i] != "\n":
                i += 1
            continue
        elif ch == "#":
            while i < n and sql[i] != "\n":
                i += 1
            continue
        elif ch == "/" and nxt == "*":
            end = sql.find("*/", i + 2)
            i = n if end == -1 else end + 2
            continue
        elif ch == ";":
            stmt = "".join(buf).strip()
            if stmt:
                statements.append(stmt)
            buf = []
        else:
            buf.append(ch)
        i += 1
    tail = "".join(buf).strip()
    if tail:
        statements.append(tail)
    return statements


_SKIP = re.compile(r"^(CREATE\s+DATABASE|USE\s)", re.IGNORECASE)


def run_script(path: Path, database: str) -> int:
    """Execute every statement of ``path`` against ``database``; return the count."""
    statements = [s for s in split_statements(path.read_text(encoding="utf-8"))
                  if not _SKIP.match(s)]
    conn = connect(database, autocommit=True)
    try:
        cur = conn.cursor()
        for stmt in statements:
            cur.execute(stmt)
            if cur.with_rows:
                cur.fetchall()
        cur.close()
    finally:
        conn.close()
    return len(statements)


def create_database(database: str) -> None:
    """CREATE DATABASE IF NOT EXISTS (connects without selecting a schema)."""
    if not re.fullmatch(r"[A-Za-z0-9_]{1,64}", database):
        raise AppError("Database names may only contain letters, digits and underscores.")
    conn = connect("", autocommit=True)
    try:
        cur = conn.cursor()
        cur.execute(f"CREATE DATABASE IF NOT EXISTS `{database}`")
        cur.close()
    finally:
        conn.close()


def drop_database(database: str) -> None:
    """DROP DATABASE - only allowed for names ending in ``_test`` (used by the tests)."""
    if not database.endswith("_test"):
        raise AppError("Refusing to drop a database whose name does not end in '_test'.")
    conn = connect("", autocommit=True)
    try:
        cur = conn.cursor()
        cur.execute(f"DROP DATABASE IF EXISTS `{database}`")
        cur.close()
    finally:
        conn.close()


def setup(database: str, *, reset: bool = False, seed: bool = True) -> None:
    create_database(database)
    run_script(SCHEMA, database)
    run_script(VIEWS, database)
    if reset:
        run_script(RESET, database)
    if seed:
        run_script(SEED, database)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Create / seed / reset the E-SCIM database.")
    parser.add_argument("--db", help="database name (default: DB_NAME from .env)")
    parser.add_argument("--reset", action="store_true",
                        help="DELETE ALL ROWS first, then reload the demo data")
    parser.add_argument("--no-seed", action="store_true", help="create tables/views only")
    parser.add_argument("--yes", action="store_true", help="skip the confirmation for --reset")
    args = parser.parse_args(argv)

    database = args.db or get_db_settings().database
    if args.reset and not args.yes:
        answer = input(f"This deletes ALL data in database '{database}'. Type the "
                       "database name to confirm: ")
        if answer.strip() != database:
            print("Cancelled - nothing was changed.")
            return 1
    try:
        setup(database, reset=args.reset, seed=not args.no_seed)
    except AppError as exc:
        print(f"ERROR: {exc}")
        return 2
    print(f"Database '{database}' is ready"
          + (" (reset to the demo data)." if args.reset else "."))
    return 0


if __name__ == "__main__":
    sys.exit(main())
