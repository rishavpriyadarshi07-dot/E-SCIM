"""Database Information: live schema, constraints and an ER diagram generated from MySQL."""
from __future__ import annotations

import streamlit as st

from config.settings import get_db_settings
from database.connection import check_connection
from services import reporting_service as R
from ui.components import page_header, picker, show_table


def _er_dot() -> str:
    lines = ['digraph ER {', 'rankdir=LR;', 'node [shape=box, style="rounded,filled", fillcolor="#E3F5F4", '
             'color="#0B1F3A", fontname="Helvetica"];', 'edge [color="#13315C", fontname="Helvetica", fontsize=9];']
    for t in R.table_names():
        lines.append(f'"{t}";')
    for fk in R.foreign_keys():
        lines.append(f'"{fk["Table"]}" -> "{fk["References"]}" [label="{fk["Column"]}"];')
    lines.append("}")
    return "\n".join(lines)


def render() -> None:
    page_header("Database Information", "Everything on this page is read live from MySQL's information_schema.")
    info = check_connection()
    cfg = get_db_settings()
    a, b, c = st.columns(3)
    a.metric("MySQL version", info["version"].split("-")[0])
    b.metric("Database", info["database"])
    c.metric("Connection", f"{cfg.host}:{cfg.port}")
    st.caption("The connection password is never displayed.")

    t1, t2, t3, t4, t5 = st.tabs(["Tables", "Columns", "Foreign keys", "CHECK constraints", "ER diagram"])
    with t1:
        show_table(R.table_counts(), key="db_tables")
        st.markdown("**View** `Active_Shipment_Tracking`: " + ("present" if R.view_exists("Active_Shipment_Tracking") else
                    "**missing** - run `python -m database.setup_db`"))
    with t2:
        tables = R.table_names()
        table = picker("Table", [(t, t) for t in tables], "db_col_table")
        if table:
            show_table(R.columns_of(table), key="db_cols")
    with t3:
        show_table(R.foreign_keys(), key="db_fk")
    with t4:
        show_table(R.check_constraints(), key="db_chk")
    with t5:
        st.caption("Arrows point from the child table (holds the foreign key) to the parent table.")
        st.graphviz_chart(_er_dot())
