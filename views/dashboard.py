"""Dashboard: live KPIs and charts, every number straight from MySQL."""
from __future__ import annotations

import streamlit as st

from services import inventory_service, reporting_service as R
from ui.components import page_header, show_table, to_frame


def _bar(rows, x: str, y: str, empty: str) -> None:
    if not rows:
        st.info(empty)
        return
    df = to_frame(rows).set_index(x)[[y]]
    st.bar_chart(df, color="#0E9F9A")


def render() -> None:
    page_header("Dashboard", "Live figures - every value below is read from MySQL each time the page loads.")
    q = st.columns([1, 1, 1, 1, 1])
    for col, (label, target) in zip(q, [("➕ Add product", "Products & Categories"), ("🛒 New order", "Orders & Order Items"),
                                         ("📦 Update stock", "Warehouses & Inventory"),
                                         ("🚚 Shipments", "Shipments & Deliveries")]):
        col.button(label, key=f"dq_{target}", on_click=lambda t=target: st.session_state.update(nav=t),
                   use_container_width=True, type="primary")
    if q[4].button("Refresh data", key="dash_refresh", use_container_width=True):
        st.rerun()

    m = R.dashboard_metrics()
    keys = list(m)
    for row in (keys[:5], keys[5:]):
        cols = st.columns(5)
        for col, key in zip(cols, row):
            col.metric(key, f"{m[key]:,}")
    if all(v == 0 for v in m.values()):
        st.info("The database is connected but empty. Load the demo data with `python -m database.setup_db`.")

    c1, c2 = st.columns(2)
    with c1, st.container(border=True):
        st.markdown("**Orders by status**")
        _bar(R.orders_by_status(), "Status", "Orders", "No orders yet.")
    with c2, st.container(border=True):
        st.markdown("**Inventory units by warehouse**")
        _bar(inventory_service.stock_by_warehouse(), "Warehouse", "Units", "No warehouses yet.")

    c3, c4 = st.columns(2)
    with c3, st.container(border=True):
        st.markdown("**Products per category**")
        _bar(R.products_by_category(), "Category", "Products", "No products yet.")
    with c4, st.container(border=True):
        st.markdown("**Payment totals by status (INR)**")
        _bar(R.payments_by_status(), "Status", "Total", "No payments yet.")

    c5, c6 = st.columns(2)
    with c5, st.container(border=True):
        st.markdown("**Completed payments by method (INR)**")
        _bar(R.payments_by_method(), "Method", "Total", "No completed payments yet.")
    with c6, st.container(border=True):
        st.markdown("**Low-stock products** (quantity below reorder level)")
        show_table(inventory_service.low_stock(), empty="No product is below its reorder level.", key="dash_low")

    st.markdown("**Recent orders**")
    show_table(R.recent_orders(), empty="No orders yet.", key="dash_recent")
