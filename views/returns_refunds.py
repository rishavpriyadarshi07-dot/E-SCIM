"""Returns & Refunds (extension tables RETURNS and REFUND)."""
from __future__ import annotations

import streamlit as st

from services import entities as E
from ui.components import page_header
from ui.crud import crud_panel


def render() -> None:
    page_header("Returns & Refunds",
                "A return belongs to a delivered order item; a refund belongs to an approved return "
                "(at most one refund per return, never more than the value of the goods returned).")
    t1, t2 = st.tabs(["Returns", "Refunds"])
    with t1:
        crud_panel(E.returns, ns="ret", filter_sources={"Status": [(s, s) for s in E.RETURN_STATUSES]})
    with t2:
        crud_panel(E.refunds, ns="ref", filter_sources={"Status": [(s, s) for s in E.REFUND_STATUSES]})
