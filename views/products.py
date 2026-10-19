"""Products & Categories."""
from __future__ import annotations

import streamlit as st

from services import entities as E
from ui.components import page_header
from ui.crud import crud_panel


def render() -> None:
    page_header("Products & Categories", "Tables PRODUCT and CATEGORY. Each product belongs to a category and a seller.")
    tab_products, tab_categories = st.tabs(["Products", "Categories"])
    with tab_products:
        crud_panel(E.products, ns="prod", filter_sources={"Category": E.products.choices("Category_ID"),
                                                          "Seller": E.products.choices("Seller_ID")})
    with tab_categories:
        crud_panel(E.categories, ns="cat")
