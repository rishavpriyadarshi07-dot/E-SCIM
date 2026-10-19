"""E-SCIM | Intelligent Order Management System - Streamlit entry point.

Run with:  streamlit run app.py
"""
from __future__ import annotations

import importlib

import streamlit as st

from config.settings import APP_TITLE, COURSE, PROJECT_NAME, TEAM, get_db_settings
from database.connection import check_connection
from database.errors import AppError
from ui.components import show_error
from ui.styles import CSS

st.set_page_config(page_title=APP_TITLE, page_icon=None, layout="wide")

# (sidebar label, module in views/)
NAVIGATION: list[tuple[str, str]] = [
    ("Dashboard", "dashboard"),
    ("Customers", "customers"),
    ("Products & Categories", "products"),
    ("Sellers & Suppliers", "suppliers"),
    ("Warehouses & Inventory", "inventory"),
    ("Orders & Order Items", "orders"),
    ("Payments", "payments"),
    ("Shipments & Deliveries", "shipments"),
    ("Returns & Refunds", "returns_refunds"),
    ("Product Reviews", "reviews"),
    ("Search & Tracking", "search_tracking"),
    ("SQL Analytics Lab", "sql_analytics"),
    ("Database Information", "database_info"),
]


def header() -> None:
    members = " &nbsp;|&nbsp; ".join(f"{name} ({reg})" for name, reg in TEAM)
    st.markdown(f"<div class='app-header'><h1>{APP_TITLE}</h1><p>{PROJECT_NAME}<br>{members} &nbsp;|&nbsp; {COURSE}</p></div>",
                unsafe_allow_html=True)


def sidebar() -> str:
    with st.sidebar:
        st.markdown("<div class='side-brand'>E-SCIM</div><div class='side-sub'>Supply chain & order management</div>",
                    unsafe_allow_html=True)
        choice = st.radio("Navigation", [label for label, _ in NAVIGATION], label_visibility="collapsed", key="nav")
        st.markdown("---")
        cfg = get_db_settings()
        st.caption(f"Database: {cfg.safe_description()}")
    return choice


def connection_failed(exc: AppError) -> None:
    st.error("E-SCIM cannot connect to the MySQL database.")
    show_error(exc)
    st.markdown(
        "**How to fix it**\n"
        "1. Start the MySQL server (Windows: *Services* -> MySQL80 -> Start).\n"
        "2. Check `DB_HOST`, `DB_PORT`, `DB_USER`, `DB_PASSWORD`, `DB_NAME` in the `.env` file "
        "(copy `.env.example` if you have not created it).\n"
        "3. Create and load the database: `python -m database.setup_db`\n"
        "4. Reload this page.")


def main() -> None:
    st.markdown(CSS, unsafe_allow_html=True)
    header()
    choice = sidebar()
    try:
        check_connection()
    except AppError as exc:
        connection_failed(exc)
        return
    module_name = dict(NAVIGATION)[choice]
    try:
        importlib.import_module(f"views.{module_name}").render()
    except AppError as exc:       # e.g. a missing table or the database going away mid-session
        show_error(exc)


main()
