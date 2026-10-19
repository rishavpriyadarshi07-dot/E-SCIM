"""SQL Analytics Lab: prewritten, read-only queries executed on MySQL."""
from __future__ import annotations

import streamlit as st

from database.errors import AppError
from services import reporting_service as R
from ui.components import page_header, picker, show_error, show_table


def render() -> None:
    page_header("SQL Analytics Lab",
                "Pick a query, adjust its parameters and run it. The statement is sent to MySQL exactly as shown "
                "(parameters are bound, not pasted into the text). Only fixed, read-only SELECT statements are available.")
    labels = {q.id: f"{q.id} - {q.title}" for q in R.LAB_QUERIES}
    qid = st.selectbox("Query", list(labels), format_func=labels.get, key="lab_query")
    q = R.LAB_BY_ID[qid]

    st.markdown(f"**Concept:** {q.concept}")
    st.markdown(f"**Purpose:** {q.purpose}")

    values: dict = {}
    if q.params:
        choices = R.lab_choices()
        cols = st.columns(len(q.params))
        for col, p in zip(cols, q.params):
            with col:
                if p.kind in ("customer", "warehouse"):
                    values[p.name] = picker(p.label, choices[p.kind], f"lab_{q.id}_{p.name}")
                else:
                    values[p.name] = st.number_input(p.label, value=p.default if p.default is not None else 0,
                                                     key=f"lab_{q.id}_{p.name}")

    st.markdown("**SQL statement**")
    st.code(q.sql, language="sql")
    if q.params:
        st.caption("Bound values: " + ", ".join(f"{k} = {v}" for k, v in values.items()))

    if st.button("Run query", type="primary", key=f"lab_run_{q.id}"):
        st.session_state["lab_ran"] = q.id
    if st.session_state.get("lab_ran") != q.id:
        st.info("Press **Run query** to execute it on MySQL.")
        return
    try:
        rows = R.run_lab_query(q.id, values)
    except AppError as exc:
        show_error(exc)
        return
    st.markdown(f"**Result returned by MySQL - {len(rows)} row(s)**")
    show_table(rows, empty="The query ran successfully but returned no rows for these parameters.",
               download_name=q.id.lower(), key=f"lab_t_{q.id}")
    st.markdown(f"**Explanation:** {q.explanation}")
