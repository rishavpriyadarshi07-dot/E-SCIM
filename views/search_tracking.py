"""Search & Tracking: one place to search every major entity and track a shipment."""
from __future__ import annotations

from datetime import date

import streamlit as st

from database.errors import AppError
from services import entities as E, order_service, search_service, shipment_service
from ui.components import page_header, picker, show_error, show_table


def _generic(svc, ns: str, label: str, filters=None) -> None:
    q = st.text_input(label, key=f"{ns}_q")
    sel = {}
    if filters:
        cols = st.columns(len(filters))
        for col, (alias, options) in zip(cols, filters.items()):
            with col:
                sel[alias] = picker(alias, options, f"{ns}_f_{alias}", allow_none="All")
    try:
        rows, total = svc.list_records(q, limit=100, filters=sel)
    except AppError as exc:
        show_error(exc)
        return
    st.caption(f"{total} match(es)" + (" - showing the first 100" if total > 100 else ""))
    show_table(rows, empty="No records match your search.", download_name=ns, key=f"{ns}_t")


def _products() -> None:
    c1, c2, c3 = st.columns([3, 2, 2])
    text = c1.text_input("Product name or description", key="sp_q")
    with c2:
        cat = picker("Category", E.products.choices("Category_ID"), "sp_cat", allow_none="All")
    with c3:
        sup = picker("Supplier", E.suppliers.choices(), "sp_sup", allow_none="All")
    p1, p2 = st.columns(2)
    lo = p1.text_input("Minimum price", key="sp_lo", placeholder="e.g. 1000")
    hi = p2.text_input("Maximum price", key="sp_hi", placeholder="e.g. 5000")
    try:
        rows = search_service.search_products(text, cat, sup, lo, hi)
    except AppError as exc:
        show_error(exc)
        return
    show_table(rows, empty="No products match your search.", download_name="product_search", key="sp_t")


def _orders() -> None:
    c1, c2 = st.columns([3, 2])
    q = c1.text_input("Order ID, customer name, e-mail or status", key="so_q")
    with c2:
        status = picker("Status", [(s, s) for s in E.ORDER_STATUSES], "so_status", allow_none="All")
    use = st.checkbox("Filter by order date", key="so_usedate")
    d1, d2 = st.columns(2)
    start = d1.date_input("From", value=date(2026, 1, 1), key="so_from", disabled=not use)
    end = d2.date_input("To", value=date.today(), key="so_to", disabled=not use)
    try:
        rows, total = order_service.list_orders(q, status, start if use else None, end if use else None, limit=100)
    except AppError as exc:
        show_error(exc)
        return
    st.caption(f"{total} match(es)")
    show_table(rows, empty="No orders match your search.", download_name="order_search", key="so_t")


def _shipments() -> None:
    q = st.text_input("Tracking number, carrier, shipment or order ID", key="ss_q")
    c1, c2 = st.columns(2)
    with c1:
        status = picker("Status", [(s, s) for s in E.SHIPMENT_STATUSES], "ss_status", allow_none="All")
    with c2:
        carrier = picker("Carrier", [(c, c) for c in shipment_service.carriers()], "ss_carrier", allow_none="All")
    rows, total = shipment_service.list_shipments(q, status, carrier, limit=100)
    st.caption(f"{total} match(es)")
    show_table(rows, empty="No shipments match your search.", download_name="shipment_search", key="ss_t")


def _inventory() -> None:
    c1, c2, c3 = st.columns([3, 2, 2])
    q = c1.text_input("Product, warehouse or location", key="si_q")
    with c2:
        wh = picker("Warehouse", E.warehouses.choices(), "si_wh", allow_none="All")
    with c3:
        prod = picker("Product", E.products.choices(), "si_prod", allow_none="All")
    low = st.checkbox("Show only low-stock records", key="si_low")
    show_table(search_service.search_inventory(q, wh, prod, low), empty="No inventory records match.",
               download_name="inventory_search", key="si_t")


def _track() -> None:
    st.markdown("Enter a tracking number (try **BD123456789**) to see the connected order, customer, warehouse and delivery.")
    number = st.text_input("Tracking number", key="trk_q")
    if not number:
        return
    try:
        info = search_service.track_shipment(number)
    except AppError as exc:
        show_error(exc)
        return
    if info is None:
        st.warning(f"No shipment has the tracking number '{number.strip()}'.")
        return
    a, b, c = st.columns(3)
    a.metric("Shipment status", info["Shipment_Status"])
    b.metric("Carrier", info["Carrier"] or "-")
    c.metric("Order status", info["Order_Status"])
    st.write(f"**Order #{info['Order_ID']}** for **{info['Customer_Name']}** - shipped from "
             f"**{info['Warehouse_Name']}** ({info['Warehouse_Location']}) on {info['Shipment_Date'] or 'not yet dispatched'}.")
    if info["Delivery_ID"]:
        st.write(f"Delivery: **{info['Delivery_Status']}** - {info['Delivery_Date']} - {info['Delivery_Address']}")
    else:
        st.write("Delivery: no delivery record yet.")
    show_table(info["items"], key="trk_items")


def render() -> None:
    page_header("Search & Tracking", "Parameterised searches over the whole database.")
    tabs = st.tabs(["Customers", "Products", "Orders", "Shipments", "Warehouses", "Inventory", "Track shipment"])
    with tabs[0]:
        _generic(E.customers, "sc", "Name, e-mail, phone or ID")
    with tabs[1]:
        _products()
    with tabs[2]:
        _orders()
    with tabs[3]:
        _shipments()
    with tabs[4]:
        _generic(E.warehouses, "sw", "Warehouse name or location")
    with tabs[5]:
        _inventory()
    with tabs[6]:
        _track()
