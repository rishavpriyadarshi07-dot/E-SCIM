"""Product reviews (extension table REVIEW)."""
from __future__ import annotations

import streamlit as st

from services import entities as E, search_service
from ui.components import page_header, show_table
from ui.crud import crud_panel


def render() -> None:
    page_header("Product Reviews",
                "Customers rate products 1-5. A review is accepted only from a customer who ordered the product, "
                "once per customer and product.")
    t1, t2 = st.tabs(["Reviews", "Average rating per product"])
    with t1:
        crud_panel(E.reviews, ns="rev", filter_sources={"Product": E.reviews.choices("Product_ID")})
    with t2:
        show_table(search_service.product_ratings(), empty="No reviews yet.", key="rev_avg")
