"""Orders & Order Items - the order management workflow."""
from __future__ import annotations

from datetime import date
from decimal import Decimal

import streamlit as st

from database.errors import AppError
from services import entities as E, order_service as O, search_service
from ui.components import (confirm_button, flash, page_header, pager, picker, run_action, show_error, show_table)

CART = "order_cart"


# ------------------------------------------------------------ new order
def _new_order_tab() -> None:
    st.markdown("**Workflow:** choose customer and warehouse -> add products -> check stock -> place the order. "
                "The order, its items, the stock deduction, the shipment and the payment record are saved in "
                "**one transaction**: either everything is stored or nothing is.")
    customers = E.customers.choices()
    warehouses = E.warehouses.choices()
    if not customers or not warehouses or not E.products.choices():
        st.warning("You need at least one customer, one warehouse and one product before placing an order.")
        return

    c1, c2 = st.columns(2)
    with c1:
        customer_id = picker("1. Customer", customers, "no_customer")
    with c2:
        warehouse_id = picker("2. Fulfilling warehouse", warehouses, "no_warehouse")

    cart: list[dict] = st.session_state.setdefault(CART, [])
    st.markdown("**3. Add products**")
    a, b, c = st.columns([3, 1, 1])
    with a:
        product_id = picker("Product", E.products.choices(), "no_product")
    with b:
        qty = st.number_input("Quantity", min_value=-1000, value=1, step=1, key="no_qty")
    with c:
        st.markdown("<div style='padding-top:28px'></div>", unsafe_allow_html=True)
        if st.button("Add to order", key="no_add"):
            if qty < 1:
                st.error("Quantity must be a whole number of 1 or more.")
            else:
                for line in cart:
                    if line["product_id"] == product_id:
                        line["quantity"] += int(qty)
                        break
                else:
                    cart.append({"product_id": product_id, "quantity": int(qty)})
                st.rerun()

    st.markdown("**4. Review the order and check stock**")
    if not cart:
        st.info("The order is empty. Add at least one product.")
        return

    prices = search_service.product_prices([l["product_id"] for l in cart])
    try:
        availability = {r["Product_ID"]: r for r in O.check_availability(cart, warehouse_id)}
    except AppError as exc:
        show_error(exc)
        return
    rows, total, all_ok = [], Decimal("0.00"), True
    for line in cart:
        a_row = availability[line["product_id"]]
        price = prices.get(line["product_id"], Decimal("0"))
        subtotal = price * line["quantity"]
        total += subtotal
        all_ok &= a_row["OK"]
        rows.append({"Product": a_row["Product"], "Quantity": line["quantity"], "Unit_Price": price,
                     "Subtotal": subtotal, "In stock here": a_row["Available"],
                     "Stock check": "OK" if a_row["OK"] else "NOT ENOUGH"})
    show_table(rows, key="no_cart")
    st.markdown(f"### Order total: INR {total:,.2f}")
    if not all_ok:
        st.error("Some items exceed the stock available in this warehouse. Reduce the quantity, remove the item "
                 "or choose another warehouse.")

    r1, r2 = st.columns(2)
    with r1:
        remove = picker("Remove a line", [(l["product_id"], str(availability[l["product_id"]]["Product"])) for l in cart],
                        "no_remove", allow_none="(choose)")
        if remove and st.button("Remove line", key="no_remove_btn"):
            st.session_state[CART] = [l for l in cart if l["product_id"] != remove]
            st.rerun()
    with r2:
        if st.button("Clear order", key="no_clear"):
            st.session_state[CART] = []
            st.rerun()

    st.markdown("**5. Payment record** (a database record only - no real payment is processed)")
    p1, p2 = st.columns(2)
    method = p1.selectbox("Payment method", ["(record payment later)", *E.PAYMENT_METHODS], key="no_method")
    status = p2.selectbox("Payment status", ["Completed", "Pending"], key="no_pstatus",
                          disabled=method.startswith("("))
    if st.button("Place order", type="primary", key="no_place", disabled=not all_ok):
        pay_method = None if method.startswith("(") else method

        def action():
            return O.place_order(customer_id, cart, warehouse_id, payment_method=pay_method,
                                 payment_status=status, order_date=date.today())

        try:
            order_id = action()
        except Exception as exc:  # noqa: BLE001
            show_error(exc)
            return
        st.session_state[CART] = []
        st.session_state["last_order_id"] = order_id
        flash("success", f"Order #{order_id} was placed. Open the 'Order details' tab to see everything connected to it.")
        st.rerun()


# ---------------------------------------------------------------- browse
def _browse_tab() -> None:
    c1, c2, c3 = st.columns([3, 2, 2])
    search = c1.text_input("Search by order ID, customer name, e-mail or status", key="ob_q")
    status = picker("Status", [(s, s) for s in E.ORDER_STATUSES], "ob_status", allow_none="All")
    customer = picker("Customer", E.customers.choices(), "ob_cust", allow_none="All")
    d1, d2, d3 = st.columns([2, 2, 2])
    use_dates = d1.checkbox("Filter by date", key="ob_usedate")
    start = d2.date_input("From", value=date(2026, 1, 1), key="ob_from", disabled=not use_dates)
    end = d3.date_input("To", value=date.today(), key="ob_to", disabled=not use_dates)
    sort = st.selectbox("Sort by", O.ORDER_SORT_COLUMNS, key="ob_sort")
    try:
        kwargs = dict(search=search, status=status, customer_id=customer, order_by=sort,
                      date_from=start if use_dates else None, date_to=end if use_dates else None)
        _, total = O.list_orders(limit=1, **kwargs)
        limit, offset = pager(total, "ob_pg")
        rows, _ = O.list_orders(limit=limit, offset=offset, **kwargs)
    except AppError as exc:
        show_error(exc)
        return
    show_table(rows, empty="No orders match your search." if (search or status or customer or use_dates)
               else "There are no orders yet.", download_name="orders", key="ob_tbl")


# --------------------------------------------------------------- details
def _details_tab() -> None:
    options = O.order_choices()
    if not options:
        st.info("There are no orders yet.")
        return
    ids = [v for v, _ in options]
    default = ids.index(st.session_state["last_order_id"]) if st.session_state.get("last_order_id") in ids else 0
    order_id = picker("Order", options, "od_pick", index=default)
    try:
        d = O.get_order_details(order_id)
    except AppError as exc:
        show_error(exc)
        return
    o = d["order"]
    h1, h2, h3, h4 = st.columns(4)
    h1.metric("Order", f"#{o['Order_ID']}")
    h2.metric("Status", o["Order_Status"])
    h3.metric("Total (INR)", f"{o['Total_Amount']:,.2f}")
    h4.metric("Order date", o["Order_Date"].isoformat() if o["Order_Date"] else "-")
    if not d["total_matches"]:
        st.error(f"Data check: the order total ({o['Total_Amount']}) differs from the sum of its items ({d['items_total']}).")

    st.markdown("**Customer** (JOIN with CUSTOMER)")
    st.write(f"{o['Customer_Name']} - {o['Customer_Email']} - {o['Customer_Phone'] or 'no phone'} - {o['Customer_Address'] or 'no address'}")
    st.markdown("**Items** (JOIN with ORDER_ITEM and PRODUCT)")
    show_table(d["items"], key="od_items")
    st.markdown("**Payment**")
    show_table([d["payment"]] if d["payment"] else [], empty="No payment has been recorded for this order yet.", key="od_pay")
    st.markdown("**Shipments and delivery** (JOIN with SHIPMENT, WAREHOUSE, DELIVERY)")
    show_table(d["shipments"], empty="No shipment yet.", key="od_ship")



def _pick_order(key: str, statuses=None):
    """Order selector shared by the Edit / Delete / Items tabs. Returns the order details or None."""
    options = O.order_choices(statuses)
    if not options:
        st.info("There are no orders yet.")
        return None
    ids = [v for v, _ in options]
    default = ids.index(st.session_state["last_order_id"]) if st.session_state.get("last_order_id") in ids else 0
    order_id = picker("Order", options, key, index=default)
    try:
        return O.get_order_details(order_id)
    except AppError as exc:
        show_error(exc)
        return None


def _edit_tab() -> None:
    """EDIT an order: date and Placed <-> Processing status (open orders only)."""
    d = _pick_order("oe_pick")
    if d is None:
        return
    o = d["order"]
    oid, status = o["Order_ID"], o["Order_Status"]
    if status not in O.OPEN_STATUSES:
        st.info(f"A '{status}' order can no longer be edited here (only Placed or Processing orders can).")
        return
    with st.form(f"od_edit_{oid}"):
        new_date = st.date_input("Order date", value=o["Order_Date"] or date.today())
        new_status = st.selectbox("Status", list(O.OPEN_STATUSES), index=list(O.OPEN_STATUSES).index(status))
        saved = st.form_submit_button("Save changes", type="primary")
    if saved:
        run_action(lambda: O.update_order(oid, order_date=new_date, order_status=new_status), f"Order #{oid} updated.")


def _delete_tab() -> None:
    """CANCEL (restores stock) and DELETE (cancelled orders only) an order."""
    d = _pick_order("odel_pick")
    if d is None:
        return
    o = d["order"]
    oid, status = o["Order_ID"], o["Order_Status"]
    st.markdown(f"Order **#{oid}** is currently **{status}**.")
    st.markdown("**Step 1 - Cancel** (restores the reserved stock, cancels the shipment, marks the payment Refunded/Failed)")
    if status not in O.OPEN_STATUSES:
        st.info(f"A '{status}' order cannot be cancelled.")
    elif confirm_button(f"Cancel order #{oid}", f"od_cancel_{oid}", prompt="Yes, cancel this order."):
        run_action(lambda: O.cancel_order(oid), f"Order #{oid} was cancelled and its stock restored.")
    st.markdown("**Step 2 - Delete** (only cancelled orders)")
    if status != "Cancelled":
        st.info("Only cancelled orders can be deleted. Cancel the order first (Step 1).")
    else:
        impact = O.delete_impact(oid)
        st.warning(f"Deleting removes this order together with {impact['items']} item(s), {impact['payments']} payment(s), "
                   f"{impact['shipments']} shipment(s) and {impact['deliveries']} delivery record(s).")
        if confirm_button(f"Delete order #{oid}", f"od_delete_{oid}"):
            st.session_state.pop("last_order_id", None)
            run_action(lambda: O.delete_order(oid), f"Order #{oid} was deleted.")


def _items_tab() -> None:
    """ADD / EDIT / REMOVE the items of an order (open and unpaid orders only)."""
    d = _pick_order("oi_pick")
    if d is None:
        return
    o, pay = d["order"], d["payment"]
    oid = o["Order_ID"]
    show_table(d["items"], empty="This order has no items.", key="oi_tbl")
    if o["Order_Status"] not in O.OPEN_STATUSES or (pay and pay["Payment_Status"] == "Completed"):
        st.info("Items are locked once an order is paid, shipped, delivered or cancelled.")
        return
    st.caption("Stock moves only by the difference, so editing and retrying never deducts twice.")
    st.markdown("**Add item**")
    a, b, c = st.columns([3, 1, 1])
    with a:
        prod = picker("Product", E.products.choices(), f"od_addp_{oid}")
    with b:
        q = st.number_input("Qty", min_value=-1000, value=1, step=1, key=f"od_addq_{oid}")
    with c:
        st.markdown("<div style='padding-top:28px'></div>", unsafe_allow_html=True)
        if st.button("Add item", key=f"od_add_{oid}"):
            run_action(lambda: O.add_order_item(oid, prod, int(q)), "Item added and stock updated.")
    if d["items"]:
        st.markdown("**Edit or remove an item**")
        item_options = [(i["Order_Item_ID"], f"{i['Product_Name']} (x{i['Quantity']})") for i in d["items"]]
        item_id = picker("Existing item", item_options, f"od_item_{oid}")
        cur = next(i for i in d["items"] if i["Order_Item_ID"] == item_id)
        new_q = st.number_input("New quantity", min_value=-1000, value=int(cur["Quantity"]), step=1,
                                key=f"od_newq_{oid}_{item_id}")
        u, r = st.columns(2)
        if u.button("Update quantity", key=f"od_upd_{oid}"):
            run_action(lambda: O.update_order_item(item_id, int(new_q)), "Quantity updated and stock adjusted.")
        if r.button("Remove item", key=f"od_rm_{oid}"):
            run_action(lambda: O.remove_order_item(item_id), "Item removed and stock restored.")


def render() -> None:
    page_header("Orders & Order Items",
                "Lifecycle: Placed -> Processing (payment completed) -> Shipped -> Delivered; Cancelled restores stock. "
                "Stock is reserved once, when the first shipment record is created (place order does this for you).")
    t1, t2, t3, t4, t5, t6 = st.tabs(["Add order", "Browse & search", "Order details", "Edit order",
                                      "Delete order", "Order items (add / edit / remove)"])
    with t1:
        _new_order_tab()
    with t2:
        _browse_tab()
    with t3:
        _details_tab()
    with t4:
        _edit_tab()
    with t5:
        _delete_tab()
    with t6:
        _items_tab()
