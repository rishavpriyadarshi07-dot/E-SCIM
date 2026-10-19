"""Payments - database records only (no payment gateway)."""
from __future__ import annotations

from datetime import date

import streamlit as st

from database.errors import AppError
from services import entities as E, order_service, payment_service as P
from ui.components import confirm_button, page_header, pager, picker, run_action, show_error, show_table


def _browse() -> None:
    c1, c2, c3 = st.columns([3, 2, 2])
    search = c1.text_input("Search by payment ID, order ID or customer", key="pay_q")
    with c2:
        status = picker("Status", [(s, s) for s in E.PAYMENT_STATUSES], "pay_status", allow_none="All")
    with c3:
        method = picker("Method", [(m, m) for m in E.PAYMENT_METHODS], "pay_method", allow_none="All")
    sort = st.selectbox("Sort by", P.SORT_COLUMNS, key="pay_sort")
    try:
        _, total = P.list_payments(search, status, method, sort, limit=1)
        limit, offset = pager(total, "pay_pg")
        rows, _ = P.list_payments(search, status, method, sort, limit=limit, offset=offset)
    except AppError as exc:
        show_error(exc)
        return
    show_table(rows, empty="No payments match your search.", download_name="payments", key="pay_tbl")
    totals = {}
    for r in rows:
        totals[r["Status"]] = totals.get(r["Status"], 0) + float(r["Amount"])
    if totals:
        st.caption("Totals on this page: " + ", ".join(f"{k}: INR {v:,.2f}" for k, v in totals.items()))


def _add() -> None:
    options = P.orders_without_payment()
    if not options:
        st.info("Every active order already has a payment record (one payment settles one order).")
        return
    order_id = picker("Order", options, "pay_add_order")
    total = order_service.get_order_details(order_id)["order"]["Total_Amount"]
    with st.form(f"pay_add_{order_id}"):
        st.caption(f"The amount must equal the order total: INR {total}")
        method = st.selectbox("Payment method", E.PAYMENT_METHODS)
        status = st.selectbox("Payment status", ("Pending", "Completed", "Failed"))
        pay_date = st.date_input("Payment date", value=date.today())
        amount = st.text_input("Amount (INR)", value=str(total))
        go = st.form_submit_button("Record payment", type="primary")
    if go:
        run_action(lambda: P.create_payment(order_id, method, status, pay_date, amount),
                   lambda pid: f"Payment #{pid} recorded for order #{order_id}.")


def _update() -> None:
    options = P.payment_choices()
    if not options:
        st.info("No payments to update.")
        return
    pid = picker("Payment", options, "pay_upd_pick")
    pay = P.get_payment(pid)
    locked = pay["Payment_Status"] in ("Completed", "Refunded")
    nxt = [pay["Payment_Status"], *sorted(P.ALLOWED_TRANSITIONS[pay["Payment_Status"]])]
    if locked:
        st.info("A completed payment is a financial record: only its status can change (to Refunded).")
    with st.form(f"pay_upd_{pid}"):
        method = st.selectbox("Payment method", E.PAYMENT_METHODS, index=E.PAYMENT_METHODS.index(pay["Payment_Method"]),
                              disabled=locked)
        status = st.selectbox("Payment status", nxt)
        pay_date = st.date_input("Payment date", value=pay["Payment_Date"] or date.today(), disabled=locked)
        amount = st.text_input("Amount (INR)", value=str(pay["Amount"]), disabled=locked)
        go = st.form_submit_button("Save changes", type="primary")
    if go:
        run_action(lambda: P.update_payment(pid, method, status, pay_date, amount), f"Payment #{pid} updated.")


def _delete() -> None:
    options = P.payment_choices()
    if not options:
        st.info("No payments to delete.")
        return
    pid = picker("Payment to delete", options, "pay_del_pick")
    st.warning("Only Pending or Failed payments can be deleted; completed and refunded payments are permanent records.")
    if confirm_button(f"Delete payment #{pid}", f"pay_del_{pid}"):
        run_action(lambda: P.delete_payment(pid), f"Payment #{pid} was deleted.")


def render() -> None:
    page_header("Payments", "Payment records for orders. Each order has at most one payment. Records only - no money moves.")
    t1, t2, t3, t4 = st.tabs(["Browse & search", "Add", "Edit", "Delete"])
    with t1:
        _browse()
    with t2:
        _add()
    with t3:
        _update()
    with t4:
        _delete()
