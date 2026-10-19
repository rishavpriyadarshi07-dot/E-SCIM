"""Shipments & Deliveries."""
from __future__ import annotations

from datetime import date

import streamlit as st

from database.errors import AppError
from services import entities as E, search_service, shipment_service as S
from ui.components import confirm_button, page_header, pager, picker, run_action, show_error, show_table


def _browse() -> None:
    c1, c2, c3 = st.columns([3, 2, 2])
    search = c1.text_input("Search by tracking number, carrier, shipment or order ID", key="sh_q")
    with c2:
        status = picker("Status", [(s, s) for s in E.SHIPMENT_STATUSES], "sh_status", allow_none="All")
    with c3:
        carrier = picker("Carrier", [(c, c) for c in S.carriers()], "sh_carrier", allow_none="All")
    sort = st.selectbox("Sort by", S.SORT_COLUMNS, key="sh_sort")
    try:
        _, total = S.list_shipments(search, status, carrier, sort, limit=1)
        limit, offset = pager(total, "sh_pg")
        rows, _ = S.list_shipments(search, status, carrier, sort, limit=limit, offset=offset)
    except AppError as exc:
        show_error(exc)
        return
    show_table(rows, empty="No shipments match your search.", download_name="shipments", key="sh_tbl")


def _create() -> None:
    st.caption("The first shipment of an order reserves its stock from the chosen warehouse (fails if stock is short). "
               "Extra shipments of the same order never deduct stock again. Orders placed through the New order "
               "workflow already have a 'Packed' shipment - use *Update / dispatch* for those.")
    orders, warehouses = S.orders_for_new_shipment(), E.warehouses.choices()
    if not orders or not warehouses:
        st.info("You need an open order and a warehouse.")
        return
    order_id = picker("Order", orders, "sh_new_order")
    warehouse_id = picker("Warehouse", warehouses, "sh_new_wh")
    with st.form(f"sh_new_{order_id}"):
        status = st.selectbox("Status", ("Packed", "In Transit"))
        carrier = st.text_input("Carrier (required to dispatch)")
        tracking = st.text_input("Tracking number (required to dispatch, must be unique)")
        ship_date = st.date_input("Shipment date", value=date.today())
        go = st.form_submit_button("Create shipment", type="primary")
    if go:
        run_action(lambda: S.create_shipment(order_id, warehouse_id, carrier, tracking, status,
                                             ship_date if status == "In Transit" else None),
                   lambda sid: f"Shipment #{sid} created.")


def _update() -> None:
    options = S.shipment_choices(("Packed", "In Transit"))
    if not options:
        st.info("No open shipments to update.")
        return
    sid = picker("Shipment", options, "sh_upd_pick")
    ship = S.get_shipment(sid)
    nxt = ["Packed", "In Transit"] if ship["Shipment_Status"] == "Packed" else ["In Transit"]
    with st.form(f"sh_upd_{sid}"):
        status = st.selectbox("Status", nxt, index=nxt.index(ship["Shipment_Status"]))
        carrier = st.text_input("Carrier", value=ship["Carrier"] or "")
        tracking = st.text_input("Tracking number", value=ship["Tracking_Number"] or "")
        ship_date = st.date_input("Shipment date", value=ship["Shipment_Date"] or date.today())
        go = st.form_submit_button("Save", type="primary")
    if go:
        run_action(lambda: S.update_shipment(sid, carrier, tracking, status, ship_date), f"Shipment #{sid} updated.")


def _delivery() -> None:
    options = S.shipment_choices(("Packed", "In Transit", "Delivered"))
    if not options:
        st.info("No shipments yet.")
        return
    sid = picker("Shipment", options, "dl_pick")
    ship = S.get_shipment(sid)
    existing = S.get_delivery_for_shipment(sid)
    st.caption("Shipment status: **%s**. %s" % (ship["Shipment_Status"],
               "A delivery record exists - saving updates it." if existing else "No delivery record yet - saving creates it."))
    default_addr = (existing or {}).get("Delivery_Address") or S.customer_address_for_order(ship["Order_ID"])
    with st.form(f"dl_form_{sid}"):
        d_date = st.date_input("Delivery date", value=(existing or {}).get("Delivery_Date") or date.today())
        statuses = list(E.DELIVERY_STATUSES)
        d_status = st.selectbox("Delivery status", statuses,
                                index=statuses.index((existing or {}).get("Delivery_Status", "Pending")))
        address = st.text_input("Delivery address", value=default_addr or "")
        go = st.form_submit_button("Save delivery record", type="primary")
    if go:
        run_action(lambda: S.record_delivery(sid, d_date, d_status, address),
                   lambda did: f"Delivery #{did} saved for shipment #{sid}.")
    st.markdown("**All delivery records**")
    show_table(S.list_deliveries(), empty="No delivery records yet.", key="dl_tbl")
    options = S.delivery_choices()
    if options:
        with st.expander("Delete a delivery record"):
            did = picker("Delivery", options, "dl_del_pick")
            if confirm_button(f"Delete delivery #{did}", f"dl_del_{did}"):
                run_action(lambda: S.delete_delivery(did), f"Delivery #{did} was deleted.")


def _delete() -> None:
    options = S.shipment_choices(("Cancelled",))
    if not options:
        st.info("Only cancelled shipments can be deleted, and there are none. Cancel an order first.")
        return
    sid = picker("Cancelled shipment", options, "sh_del_pick")
    if confirm_button(f"Delete shipment #{sid}", f"sh_del_{sid}"):
        run_action(lambda: S.delete_shipment(sid), f"Shipment #{sid} was deleted.")


def _view() -> None:
    st.markdown("Rows of the database **view** `Active_Shipment_Tracking` (shipments not yet delivered or cancelled). "
                "Shipments without a delivery record show empty delivery columns because the view uses a LEFT JOIN.")
    show_table(search_service.active_shipment_view(), empty="There are no active shipments.", key="sh_view")


def render() -> None:
    page_header("Shipments & Deliveries", "Dispatch orders from a warehouse and record their delivery.")
    t1, t2, t3, t4, t5, t6 = st.tabs(["Browse & search", "Add", "Edit / dispatch", "Record delivery",
                                      "Delete", "Active tracking view"])
    with t1:
        _browse()
    with t2:
        _create()
    with t3:
        _update()
    with t4:
        _delivery()
    with t5:
        _delete()
    with t6:
        _view()
