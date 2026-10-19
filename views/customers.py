"""Customers: CRUD, search and order history."""
from __future__ import annotations

import streamlit as st

from services import entities as E, order_service
from ui.components import page_header, show_table
from ui.crud import crud_panel


def _history(record: dict) -> None:
    st.markdown("**Order history**")
    rows, _ = order_service.list_orders(customer_id=record["Customer_ID"], limit=100)
    show_table(rows, empty="This customer has not placed any orders yet.", key="cust_hist")


def render() -> None:
    page_header("Customers", "Create, search, update and delete customers (table CUSTOMER).")
    crud_panel(E.customers, ns="cust", detail_extra=_history)
