"""Application exceptions and translation of MySQL errors into friendly text.

Every exception that may reach the user derives from :class:`AppError` and
carries a message that is safe to display (no passwords, no SQL, no stack
traces). Unknown database errors are reduced to a generic message; the
original exception stays available as ``__cause__`` for debugging.
"""
from __future__ import annotations

import re

import mysql.connector


class AppError(Exception):
    """Base class for errors whose message may be shown to the user."""


class ValidationError(AppError):
    """One or more input values are invalid."""

    def __init__(self, messages: str | list[str]):
        self.messages = [messages] if isinstance(messages, str) else list(messages)
        super().__init__("; ".join(self.messages))


class NotFoundError(AppError):
    """A referenced record does not exist."""


class IntegrityViolation(AppError):
    """A database integrity rule (key / constraint) would be broken."""


class BusinessRuleError(AppError):
    """An operation is not allowed by the order lifecycle rules."""


class InsufficientStockError(BusinessRuleError):
    """Requested quantity exceeds the stock available."""


class DatabaseConnectionError(AppError):
    """MySQL could not be reached or the credentials were rejected."""


_KEY_FIELD_HINTS = (
    ("email", "email address"),
    ("tracking", "tracking number"),
    ("uq_inventory", "warehouse + product combination"),
    ("uq_supplier_product", "supplier + product combination"),
    ("uq_review", "customer + product review"),
    ("uq_payment", "payment for this order"),
    ("uq_refund", "refund for this return"),
    ("uq_delivery", "delivery record for this shipment"),
)


def _duplicate_message(text: str) -> str:
    match = re.search(r"for key '([^']+)'", text)
    key = match.group(1).split(".")[-1].lower() if match else ""
    for needle, label in _KEY_FIELD_HINTS:
        if needle in key:
            return f"A record with this {label} already exists."
    # Review-2 databases have unnamed UNIQUE keys such as 'Order_ID' / 'Shipment_ID'.
    if key in {"order_id", "payment_ibfk_1"}:
        return "A payment already exists for this order."
    if key == "shipment_id":
        return "A delivery record already exists for this shipment."
    return "A record with the same unique value already exists."


def translate_db_error(exc: mysql.connector.Error) -> AppError:
    """Convert a mysql-connector error into an :class:`AppError`."""
    errno = getattr(exc, "errno", None)
    text = str(exc)
    if errno == 1062:
        err: AppError = IntegrityViolation(_duplicate_message(text))
    elif errno == 1451:
        err = IntegrityViolation(
            "This record is still referenced by other records, so it cannot be "
            "deleted or changed. Remove or reassign the dependent records first."
        )
    elif errno == 1452:
        err = IntegrityViolation(
            "A referenced record does not exist (invalid foreign key). "
            "Choose an existing record from the list."
        )
    elif errno == 3819:
        match = re.search(r"Check constraint '([^']+)'", text)
        name = match.group(1) if match else "a CHECK rule"
        err = IntegrityViolation(
            f"A value breaks the database rule '{name}' "
            "(for example a negative amount or an unknown status)."
        )
    elif errno in (1048, 1364):
        err = ValidationError("A required value is missing.")
    elif errno in (1406, 1264):
        err = ValidationError("A value is too long or out of the allowed range.")
    elif errno in (1292, 1411):
        err = ValidationError("A date or number has an invalid format.")
    elif errno in (1205, 1213):
        err = BusinessRuleError(
            "The record is being changed by another operation. Please try again."
        )
    else:
        err = AppError("A database error occurred. The operation was not completed.")
    err.__cause__ = exc
    return err
