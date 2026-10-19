"""Application settings.

All database credentials come from environment variables, which are loaded
from a local ``.env`` file when one exists. Nothing secret is hard-coded:
copy ``.env.example`` to ``.env`` and fill in your own values.

Settings are read on every call (not cached at import time) so that tests
and the app always see the current environment.
"""
from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DATABASE_DIR = PROJECT_ROOT / "database"

# override=False -> real environment variables win over the .env file.
load_dotenv(PROJECT_ROOT / ".env", override=False)

APP_TITLE = "E-SCIM | Intelligent Order Management System"
PROJECT_NAME = "E-Commerce Supply Chain & Intelligent Order Management System"
TEAM = (
    ("Rishav Priyadarshi", "25BCE2026"),
    ("Maanya Pankil Patel", "25BCE2021"),
)
COURSE = "Database Management Systems (DBMS)"

DEFAULT_DB_NAME = "retail_system"          # database name used in Review 2
DEFAULT_TEST_DB_NAME = "retail_system_test"


@dataclass(frozen=True)
class DbSettings:
    host: str
    port: int
    user: str
    password: str = ""
    database: str = DEFAULT_DB_NAME

    def safe_description(self) -> str:
        """Connection summary that never includes the password."""
        return f"{self.user}@{self.host}:{self.port}/{self.database}"


def get_db_settings(database: str | None = None) -> DbSettings:
    """Read the MySQL settings from the environment."""
    raw_port = os.getenv("DB_PORT", "3306").strip() or "3306"
    try:
        port = int(raw_port)
    except ValueError:
        port = -1  # rejected with a clear message in database.connection
    return DbSettings(
        host=os.getenv("DB_HOST", "127.0.0.1").strip() or "127.0.0.1",
        port=port,
        user=os.getenv("DB_USER", "root").strip() or "root",
        password=os.getenv("DB_PASSWORD", ""),
        database=database or os.getenv("DB_NAME", DEFAULT_DB_NAME).strip() or DEFAULT_DB_NAME,
    )


def get_test_db_name() -> str:
    return os.getenv("TEST_DB_NAME", DEFAULT_TEST_DB_NAME).strip() or DEFAULT_TEST_DB_NAME
