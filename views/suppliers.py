"""Sellers & Suppliers (and which supplier supplies which product)."""
from __future__ import annotations

import streamlit as st

from services import entities as E
from ui.components import page_header
from ui.crud import crud_panel


def render() -> None:
    page_header("Sellers & Suppliers",
                "SELLER sells products to customers; SUPPLIER supplies products to the business "
                "(many-to-many through SUPPLIER_PRODUCT).")
    t1, t2, t3 = st.tabs(["Suppliers", "Supplier products", "Sellers"])
    with t1:
        crud_panel(E.suppliers, ns="sup")
    with t2:
        crud_panel(E.supplier_products, ns="sp", filter_sources={"Supplier": E.supplier_products.choices("Supplier_ID"),
                                                                 "Product": E.supplier_products.choices("Product_ID")})
    with t3:
        crud_panel(E.sellers, ns="sel")
