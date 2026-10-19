"""Landing page: storefront-style welcome screen with live numbers and shortcuts to every section."""
from __future__ import annotations

import streamlit as st

from database.connection import query
from services import reporting_service as R

# (icon, title, description, target sidebar label)
GROUPS: list[tuple[str, list[tuple[str, str, str, str]]]] = [
    ("Shop & catalogue", [
        ("👥", "Customers", "Register and manage buyers.", "Customers"),
        ("📦", "Products", "Catalogue, categories and prices.", "Products & Categories"),
        ("🏪", "Sellers & Suppliers", "Who sells and who supplies.", "Sellers & Suppliers"),
    ]),
    ("Orders & fulfilment", [
        ("🛒", "Orders", "Place, edit and cancel orders.", "Orders & Order Items"),
        ("💳", "Payments", "Payment record per order.", "Payments"),
        ("🚚", "Shipments", "Dispatch, track and deliver.", "Shipments & Deliveries"),
        ("🏬", "Inventory", "Stock and low-stock alerts.", "Warehouses & Inventory"),
    ]),
    ("After-sales", [
        ("↩️", "Returns & Refunds", "Handle returned items and refunds.", "Returns & Refunds"),
        ("⭐", "Product Reviews", "Customer ratings and feedback.", "Product Reviews"),
    ]),
    ("Insights & tools", [
        ("📊", "Dashboard", "Live KPIs and charts.", "Dashboard"),
        ("🔎", "Search & Tracking", "Find products, orders; track a shipment.", "Search & Tracking"),
        ("🧪", "SQL Analytics Lab", "Run and read the project's SQL queries.", "SQL Analytics Lab"),
        ("🗄️", "Database Information", "Tables, keys and constraints.", "Database Information"),
    ]),
]


def _go(label: str) -> None:
    st.session_state["nav"] = label


def _topbar() -> None:
    with st.container(key="topbar"):
        cols = st.columns([1.6, 1.3, 1, 1.3, 1.3, 1.1, 1.9])
        cols[0].markdown("<div class='tb-brand'><span class='tb-logo'>E</span> E-SCIM</div>", unsafe_allow_html=True)
        for col, (text, target) in zip(cols[1:6], [("Dashboard", "Dashboard"), ("Orders", "Orders & Order Items"),
                                                    ("Inventory", "Warehouses & Inventory"),
                                                    ("Shipments", "Shipments & Deliveries"),
                                                    ("SQL Lab", "SQL Analytics Lab")]):
            col.button(text, key=f"tb_{target}", on_click=_go, args=(target,), use_container_width=True)
        cols[6].button("Open Dashboard", key="tb_cta", on_click=_go, args=("Dashboard",), type="primary",
                       use_container_width=True)


_ILLUSTRATION = """
<svg viewBox="0 0 420 300" xmlns="http://www.w3.org/2000/svg" role="img" aria-label="Supply chain illustration">
  <defs><linearGradient id="g1" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#0E9F9A"/><stop offset="1" stop-color="#13315C"/></linearGradient></defs>
  <ellipse cx="210" cy="262" rx="190" ry="18" fill="#0B1F3A" opacity=".08"/>
  <rect x="30" y="110" width="150" height="140" rx="8" fill="#0B1F3A"/>
  <polygon points="22,112 105,60 188,112" fill="url(#g1)"/>
  <rect x="58" y="150" width="94" height="100" rx="4" fill="#13315C"/>
  <g fill="#0E9F9A" opacity=".9"><rect x="64" y="158" width="38" height="8"/><rect x="64" y="174" width="38" height="8"/><rect x="108" y="158" width="38" height="8"/><rect x="108" y="174" width="38" height="8"/></g>
  <rect x="80" y="196" width="50" height="54" rx="3" fill="#E3F5F4"/>
  <rect x="215" y="170" width="120" height="70" rx="6" fill="url(#g1)"/>
  <rect x="335" y="190" width="55" height="50" rx="6" fill="#0B1F3A"/>
  <rect x="348" y="198" width="30" height="20" rx="3" fill="#BFE9E7"/>
  <circle cx="252" cy="246" r="15" fill="#1B2B40"/><circle cx="252" cy="246" r="6" fill="#E3F5F4"/>
  <circle cx="360" cy="246" r="15" fill="#1B2B40"/><circle cx="360" cy="246" r="6" fill="#E3F5F4"/>
  <rect x="232" y="184" width="40" height="32" rx="3" fill="#F6C26B"/><rect x="278" y="196" width="40" height="20" rx="3" fill="#F29E8E"/>
  <path d="M190 110 Q230 40 300 70" stroke="#0E9F9A" stroke-width="3" fill="none" stroke-dasharray="6 6"/>
  <circle cx="300" cy="70" r="10" fill="#0E9F9A"/><circle cx="300" cy="70" r="4" fill="#fff"/>
</svg>"""


def _hero(m: dict) -> None:
    with st.container(key="hero"):
        left, right = st.columns([1.15, 1])
        with left:
            st.markdown(
                "<div class='hero-tag'>Live on MySQL 8 &middot; DBMS course project</div>"
                "<div class='hero-h1'>INTEGRATED E-COMMERCE &amp; <span>SUPPLY CHAIN</span> MANAGEMENT SUITE</div>"
                "<p class='hero-p'>Streamline customers, products, warehouses, orders, payments and shipments in one "
                "database-backed platform, with validated forms, live stock control and SQL analytics.</p>",
                unsafe_allow_html=True)
            b1, b2, _ = st.columns([1.3, 1.3, 0.5])
            b1.markdown("<a class='hero-link' href='#modules'>Explore Platform</a>", unsafe_allow_html=True)
            b2.button("Open Dashboard", key="hero_dash", on_click=_go, args=("Dashboard",), type="primary",
                      use_container_width=True)
        with right:
            st.markdown(
                f"<div class='hero-art'>{_ILLUSTRATION}<div class='mock'>"
                f"<div class='mock-t'>Live snapshot</div>"
                f"<div class='mock-row'><b>{m['Orders']}</b><span>Orders</span></div>"
                f"<div class='mock-row'><b>{m['Inventory units']:,}</b><span>Units in stock</span></div>"
                f"<div class='mock-row warn'><b>{m['Low-stock items']}</b><span>Low-stock</span></div>"
                f"</div></div>", unsafe_allow_html=True)


def _highlights(m: dict) -> None:
    items = [("📦", "Inventory", f"{m['Inventory units']:,} units across {m['Warehouses']} warehouses",
              "Warehouses & Inventory"),
             ("🛒", "Orders", f"{m['Orders']} orders, {m['Open orders']} open", "Orders & Order Items"),
             ("🏪", "Suppliers", f"{m['Suppliers']} suppliers linked to products", "Sellers & Suppliers"),
             ("📊", "Analytics", "10 SQL query categories, run live", "SQL Analytics Lab")]
    cols = st.columns(4)
    for col, (icon, name, text, target) in zip(cols, items):
        with col.container(border=True):
            st.markdown(f"<div class='tile-icon'>{icon}</div><div class='tile-name'>{name}</div>"
                        f"<div class='tile-desc'>{text}</div>", unsafe_allow_html=True)
            st.button("Open →", key=f"hl_{name}", on_click=_go, args=(target,), use_container_width=True)


def _quick_actions() -> None:
    st.markdown("<div class='section-title'>Quick actions</div>", unsafe_allow_html=True)
    cols = st.columns(4)
    actions = [("🛒 Place a new order", "Orders & Order Items"), ("➕ Add a customer", "Customers"),
               ("🚚 Track a shipment", "Search & Tracking"), ("⚠️ View low stock", "Warehouses & Inventory")]
    for col, (text, target) in zip(cols, actions):
        col.button(text, key=f"qa_{target}_{text}", on_click=_go, args=(target,), use_container_width=True,
                   type="primary")


def _featured_products() -> None:
    rows = query(
        "SELECT p.Product_ID, p.Product_Name, p.Price, c.Category_Name "
        "FROM PRODUCT p LEFT JOIN CATEGORY c ON c.Category_ID = p.Category_ID "
        "ORDER BY p.Product_ID LIMIT 4")
    if not rows:
        return
    st.markdown("<div class='section-title'>From the catalogue</div>", unsafe_allow_html=True)
    cols = st.columns(len(rows))
    for col, r in zip(cols, rows):
        col.markdown(
            f"<div class='prod-card'><div class='prod-cat'>{r['Category_Name'] or 'Uncategorised'}</div>"
            f"<div class='prod-name'>{r['Product_Name']}</div>"
            f"<div class='prod-price'>INR {float(r['Price']):,.2f}</div></div>", unsafe_allow_html=True)
    st.button("Browse all products →", key="home_all_products", on_click=_go, args=("Products & Categories",))


def _sections() -> None:
    for title, cards in GROUPS:
        st.markdown(f"<div class='tile-group'>{title}</div>", unsafe_allow_html=True)
        cols = st.columns(len(cards))
        for col, (icon, name, desc, target) in zip(cols, cards):
            with col.container(border=True):
                st.markdown(f"<div class='tile-icon'>{icon}</div><div class='tile-name'>{name}</div>"
                            f"<div class='tile-desc'>{desc}</div>", unsafe_allow_html=True)
                st.button("Open →", key=f"open_{target}_{name}", on_click=_go, args=(target,),
                          use_container_width=True)


def render() -> None:
    m = R.dashboard_metrics()
    _topbar()
    _hero(m)
    _highlights(m)
    _quick_actions()
    _featured_products()
    st.markdown("<div id='modules'></div><div class='section-title'>All modules</div>", unsafe_allow_html=True)
    _sections()
    st.markdown("<div class='footer-note'>E-SCIM &middot; Rishav Priyadarshi (25BCE2026) &middot; "
                "Maanya Pankil Patel (25BCE2021) &middot; Database Management Systems</div>",
                unsafe_allow_html=True)
