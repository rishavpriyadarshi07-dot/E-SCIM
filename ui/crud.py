"""Generic CRUD panel: Browse/Search, Add, Edit, Delete for any ``EntityService``."""
from __future__ import annotations

from datetime import date
from typing import Any, Callable

import streamlit as st

from database.errors import AppError
from services.base import EntityService, Field
from ui.components import confirm_button, pager, picker, run_action, show_error, show_table

SortOptions = dict[str, Any]


def _ver(ns: str) -> int:
    return st.session_state.get(f"{ns}_ver", 0)


def _bump(ns: str) -> None:
    st.session_state[f"{ns}_ver"] = _ver(ns) + 1


def _input(f: Field, svc: EntityService, key: str, current: Any = None, *, disabled: bool = False) -> Any:
    """Render one widget for field ``f``; return its raw value."""
    label = f.label + (" *" if f.required else "")
    if f.kind == "fk":
        opts = svc.choices(f.name)
        values = [v for v, _ in opts]
        idx = values.index(current) if current in values else 0
        return picker(label, opts, key, index=idx) if not disabled else st.text_input(
            label, dict(opts).get(current, str(current)), key=key, disabled=True)
    if f.kind == "choice":
        idx = f.choices.index(current) if current in f.choices else 0
        return st.selectbox(label, f.choices, index=idx, key=key, disabled=disabled)
    if f.kind == "date":
        return st.date_input(label, value=current or date.today(), key=key, disabled=disabled, help=f.help or None)
    if f.kind == "int":
        lo = int(f.minimum if f.minimum is not None else 0)
        hi = int(f.maximum if f.maximum is not None else 2_000_000_000)
        value = int(current) if current is not None else lo
        # Negative numbers are deliberately typeable so the application's own validation message is shown.
        return st.number_input(label, min_value=-1_000_000, max_value=hi, value=value, step=1,
                               key=key, disabled=disabled, help=f.help or None)
    if f.kind == "textarea":
        return st.text_area(label, value=current or "", key=key, disabled=disabled)
    # text / email / phone / decimal: plain text so the server-side validation is what the user sees
    shown = "" if current is None else str(current)
    return st.text_input(label, value=shown, key=key, disabled=disabled, help=f.help or None,
                         placeholder={"email": "name@example.com", "phone": "9876543210", "decimal": "0.00"}.get(f.kind))


def crud_panel(svc: EntityService, *, ns: str, filter_sources: dict[str, list[tuple[Any, str]]] | None = None,
               detail_extra: Callable[[dict[str, Any]], None] | None = None,
               allow_add: bool = True, allow_edit: bool = True, allow_delete: bool = True) -> None:
    spec = svc.spec
    tabs = ["Browse & search", "Details"] + (["Add"] if allow_add else []) + (["Edit"] if allow_edit else []) + (
        ["Delete"] if allow_delete and spec.allow_delete else [])
    panes = dict(zip(tabs, st.tabs(tabs)))

    # ------------------------------------------------------------- browse
    with panes["Browse & search"]:
        c1, c2, c3 = st.columns([3, 2, 1])
        search = c1.text_input(f"Search {spec.title.lower()}s", key=f"{ns}_q",
                               placeholder="type part of a name, ID, e-mail ...")
        order_by = c2.selectbox("Sort by", spec.order_columns, key=f"{ns}_sort")
        desc = c3.checkbox("Descending", key=f"{ns}_desc")
        filters: dict[str, Any] = {}
        if filter_sources:
            cols = st.columns(len(filter_sources))
            for col, (alias, options) in zip(cols, filter_sources.items()):
                with col:
                    filters[alias] = picker(alias, options, f"{ns}_f_{alias}", allow_none="All")
        try:
            _, total = svc.list_records(search, order_by, desc, limit=1, filters=filters)
            limit, offset = pager(total, f"{ns}_pg")
            rows, total = svc.list_records(search, order_by, desc, limit=limit, offset=offset, filters=filters)
        except AppError as exc:
            show_error(exc)
            rows = []
        show_table(rows, empty=f"No {spec.title.lower()} records match your search." if search or any(filters.values())
                   else f"There are no {spec.title.lower()} records yet. Use the Add tab to create one.",
                   download_name=ns, key=f"{ns}_browse")

    # ------------------------------------------------------------ details
    with panes["Details"]:
        options = svc.choices()
        if not options:
            st.info(f"No {spec.title.lower()} records yet.")
        else:
            rid = picker(f"Choose a {spec.title.lower()}", options, f"{ns}_detail_pick")
            try:
                record = svc.get(rid)
                st.table({"Field": list(record.keys()), "Value": ["" if v is None else str(v) for v in record.values()]})
                if detail_extra:
                    detail_extra(record)
            except AppError as exc:
                show_error(exc)

    # ---------------------------------------------------------------- add
    if allow_add:
        with panes["Add"]:
            ver = _ver(ns)
            with st.form(f"{ns}_add_form_{ver}"):
                raw = {f.name: _input(f, svc, f"{ns}_add_{f.name}_{ver}") for f in spec.fields if f.in_form}
                submitted = st.form_submit_button(f"Add {spec.title.lower()}", type="primary")
            if submitted:
                if run_action(lambda: svc.create(raw), lambda new_id: f"{spec.title} #{new_id} was added.", rerun=False):
                    _bump(ns)
                    st.rerun()

    # --------------------------------------------------------------- edit
    if allow_edit:
        with panes["Edit"]:
            options = svc.choices()
            if not options:
                st.info(f"No {spec.title.lower()} records to edit.")
            else:
                rid = picker(f"Choose the {spec.title.lower()} to edit", options, f"{ns}_edit_pick")
                try:
                    record = svc.get(rid)
                except AppError as exc:
                    show_error(exc)
                    record = None
                if record:
                    with st.form(f"{ns}_edit_form_{rid}"):
                        raw = {f.name: _input(f, svc, f"{ns}_edit_{rid}_{f.name}", record.get(f.name),
                                              disabled=not f.editable)
                               for f in spec.fields if f.in_form}
                        saved = st.form_submit_button("Save changes", type="primary")
                    if saved:
                        # fixed fields are shown disabled; they are ignored by the service
                        run_action(lambda: svc.update(rid, raw), f"{spec.title} #{rid} was updated.")

    # ------------------------------------------------------------- delete
    if allow_delete and spec.allow_delete:
        with panes["Delete"]:
            options = svc.choices()
            if not options:
                st.info(f"No {spec.title.lower()} records to delete.")
            else:
                rid = picker(f"Choose the {spec.title.lower()} to delete", options, f"{ns}_del_pick")
                st.warning("Deleting is permanent. A record that other records still refer to cannot be deleted - "
                           "the database protects its relationships.")
                if confirm_button(f"Delete {spec.title.lower()} #{rid}", f"{ns}_del_{rid}"):
                    run_action(lambda: svc.delete(rid), f"{spec.title} #{rid} was deleted.")
