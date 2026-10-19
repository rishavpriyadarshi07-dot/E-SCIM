"""Reusable Streamlit helpers shared by every page."""
from __future__ import annotations

import sys
import traceback
from datetime import date, datetime
from decimal import Decimal
from typing import Any, Callable

import pandas as pd
import streamlit as st

from database.errors import AppError, ValidationError

_STATUS_COLUMNS = {"Status", "Stock_Status", "Payment", "Shipment", "Order_Status", "Payment_Status",
                   "Shipment_Status", "Delivery_Status"}
_GOOD = {"Completed", "Delivered", "OK", "Processed", "Approved", "Shipped", "In Transit", "Processing"}
_WARN = {"Pending", "Placed", "Packed", "Requested", "Returned"}
_BAD = {"Failed", "Cancelled", "LOW", "Rejected", "Refunded"}


# ---------------------------------------------------------------- messages
def flash(kind: str, message: str) -> None:
    """Queue a message that survives the next ``st.rerun()``."""
    st.session_state.setdefault("_flash", []).append((kind, message))


def show_flash() -> None:
    for kind, message in st.session_state.pop("_flash", []):
        {"success": st.success, "error": st.error, "warning": st.warning}.get(kind, st.info)(message)


def show_error(exc: BaseException) -> None:
    """Friendly rendering of an exception. Internal details are never shown."""
    if isinstance(exc, ValidationError) and len(exc.messages) > 1:
        st.error("Please fix the following:\n\n" + "\n".join(f"- {m}" for m in exc.messages))
    elif isinstance(exc, AppError):
        st.error(str(exc))
    else:  # unexpected bug: log for the developer, keep the screen clean
        print("Unexpected error:\n" + "".join(traceback.format_exception(exc)), file=sys.stderr)
        st.error("Something unexpected went wrong. The operation was not completed. "
                 "Details were written to the application log.")


def run_action(action: Callable[[], Any], success: str | Callable[[Any], str], *, rerun: bool = True) -> bool:
    """Run ``action``; on success flash ``success`` and rerun the page so all tables refresh."""
    try:
        result = action()
    except Exception as exc:  # noqa: BLE001 - every failure is reported, never swallowed silently
        show_error(exc)
        return False
    flash("success", success(result) if callable(success) else success)
    if rerun:
        st.rerun()
    return True


def confirm_button(label: str, key: str, *, prompt: str = "I understand this cannot be undone.",
                   danger: bool = True) -> bool:
    """Two-step confirmation: tick the box, then press the button. True only on that click."""
    ok = st.checkbox(prompt, key=f"{key}_confirm")
    return st.button(label, key=f"{key}_btn", disabled=not ok, type="primary" if not danger else "secondary")


def page_header(title: str, subtitle: str = "") -> None:
    st.subheader(title)
    if subtitle:
        st.markdown(f"<div class='page-sub'>{subtitle}</div>", unsafe_allow_html=True)
    show_flash()


# ------------------------------------------------------------------ tables
def _color(value: Any) -> str:
    text = str(value)
    if text in _BAD:
        return "background-color:#FDE5E5;color:#9B1C1C"
    if text in _WARN:
        return "background-color:#FFF3D6;color:#8A5A00"
    if text in _GOOD:
        return "background-color:#E3F5F4;color:#0B6F6C"
    return ""


def _plain(value: Any) -> Any:
    if isinstance(value, Decimal):
        return float(value)
    return value


def to_frame(rows: list[dict[str, Any]]) -> pd.DataFrame:
    df = pd.DataFrame([{k: _plain(v) for k, v in r.items()} for r in rows])
    for col in df.columns:           # keep dates readable
        if df[col].map(lambda v: isinstance(v, (date, datetime))).any():
            df[col] = df[col].map(lambda v: v.isoformat() if isinstance(v, (date, datetime)) else v)
    return df


def show_table(rows: list[dict[str, Any]], *, empty: str = "No records to display.",
               download_name: str | None = None, key: str = "tbl") -> None:
    """Readable table with status colouring, an empty-state message and optional CSV export."""
    if not rows:
        st.info(empty)
        return
    df = to_frame(rows)
    shown: Any = df
    status_cols = [c for c in df.columns if c in _STATUS_COLUMNS]
    if status_cols:
        try:
            shown = df.style.map(_color, subset=status_cols)
        except Exception:  # Styler needs jinja2; fall back to the plain table
            shown = df
    money = [c for c in df.columns if c in ("Price", "Amount", "Total_Amount", "Subtotal", "Unit_Price", "Total",
                                              "Supply_Price", "Order_Total")]
    config = {c: st.column_config.NumberColumn(c, format="%.2f") for c in money}
    st.dataframe(shown, hide_index=True, column_config=config or None)
    if download_name:
        st.download_button("Download CSV", df.to_csv(index=False).encode("utf-8"), f"{download_name}.csv",
                           "text/csv", key=f"{key}_dl")


def picker(label: str, options: list[tuple[Any, str]], key: str, *, allow_none: str | None = None,
           index: int | None = None) -> Any:
    """Selectbox over (value, label) pairs. Returns the value (or None for the 'none' choice)."""
    values: list[Any] = ([None] if allow_none else []) + [v for v, _ in options]
    labels = {v: t for v, t in options}
    if allow_none:
        labels[None] = allow_none
    if not values:
        st.info(f"No options available for {label.lower()}.")
        return None
    return st.selectbox(label, values, format_func=lambda v: labels[v], key=key,
                        index=index if index is not None else 0)


def pager(total: int, key: str, default_size: int = 10) -> tuple[int, int]:
    """Page-size / page-number controls. Returns (limit, offset)."""
    c1, c2, c3 = st.columns([1, 1, 3])
    size = c1.selectbox("Rows per page", [10, 25, 50, 100], index=[10, 25, 50, 100].index(default_size), key=f"{key}_size")
    pages = max(1, -(-total // size))
    page = c2.number_input("Page", min_value=1, max_value=pages, value=1, step=1, key=f"{key}_page")
    c3.markdown(f"<div style='padding-top:30px;color:#5B6B80'>{total} record(s) - page {int(page)} of {pages}</div>",
                unsafe_allow_html=True)
    return size, (int(page) - 1) * size


def badge(text: str, kind: str = "ok") -> str:
    return f"<span class='badge badge-{kind}'>{text}</span>"
