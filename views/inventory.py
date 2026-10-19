"""Warehouses & Inventory: CRUD, stock adjustment, low-stock report."""
from __future__ import annotations

import streamlit as st

from services import entities as E, inventory_service
from ui.components import page_header, picker, run_action, show_table, to_frame
from ui.crud import crud_panel


def _adjust_tab() -> None:
    st.markdown("Change the quantity of one stock record. The change is validated (never below zero), "
                "saved to MySQL inside a transaction, and the *Last updated* date is set automatically.")
    options = E.inventory.choices()
    if not options:
        st.info("No inventory records yet.")
        return
    inv_id = picker("Inventory record", options, "inv_adj_pick")
    row = E.inventory.get(inv_id)
    st.caption(f"Current quantity: **{row['Quantity_Available']}** - reorder level: **{row['Reorder_Level']}**")
    mode = st.radio("Method", ["Set to a new quantity", "Add / remove units"], horizontal=True, key="inv_adj_mode")
    with st.form(f"inv_adj_form_{inv_id}_{mode}"):
        if mode.startswith("Set"):
            value = st.number_input("New quantity", min_value=-1_000_000, value=int(row["Quantity_Available"]), step=1)
        else:
            value = st.number_input("Units to add (use a negative number to remove)", min_value=-1_000_000,
                                    value=0, step=1)
        go = st.form_submit_button("Apply stock change", type="primary")
    if go:
        if mode.startswith("Set"):
            run_action(lambda: inventory_service.adjust(inv_id, set_to=int(value)),
                       lambda q: f"Stock updated - quantity is now {q}.")
        else:
            run_action(lambda: inventory_service.adjust(inv_id, delta=int(value)),
                       lambda q: f"Stock updated - quantity is now {q}.")


def _low_stock_tab() -> None:
    wh = picker("Warehouse", E.warehouses.choices(), "inv_low_wh", allow_none="All warehouses")
    rows = inventory_service.low_stock(wh)
    if rows:
        st.warning(f"{len(rows)} stock record(s) are below their reorder level.")
    show_table(rows, empty="Good news - no product is below its reorder level.", download_name="low_stock", key="inv_low")


def render() -> None:
    page_header("Warehouses & Inventory",
                "Stock for each product in each warehouse (table INVENTORY). Low stock = quantity below the reorder level.")
    t_inv, t_adj, t_low, t_sum, t_wh = st.tabs(["Inventory", "Adjust stock", "Low-stock report",
                                                 "Stock by warehouse", "Warehouses"])
    with t_inv:
        crud_panel(E.inventory, ns="inv", filter_sources={"Warehouse": E.inventory.choices("Warehouse_ID"),
                                                          "Product": E.inventory.choices("Product_ID")})
    with t_adj:
        _adjust_tab()
    with t_low:
        _low_stock_tab()
    with t_sum:
        rows = inventory_service.stock_by_warehouse()
        show_table(rows, empty="No warehouses yet.", key="inv_sum")
        if rows:
            st.bar_chart(to_frame(rows).set_index("Warehouse")[["Units"]], color="#0E9F9A")
    with t_wh:
        crud_panel(E.warehouses, ns="wh")
