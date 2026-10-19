"""Application-level input validation.

These checks run BEFORE any SQL is sent, so the user gets a precise message
instead of a raw database error. MySQL constraints remain the final safety
net (they are tested separately). Every function either returns a cleaned
value or raises ``ValueError`` with a user-readable message; ``clean_fields``
collects all problems into one :class:`~database.errors.ValidationError`.
"""
from __future__ import annotations

import re
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from typing import Any

from database.errors import ValidationError

EMAIL_RE = re.compile(r"^[A-Za-z0-9._%+\-]+@[A-Za-z0-9\-]+(\.[A-Za-z0-9\-]+)*\.[A-Za-z]{2,}$")
PHONE_RE = re.compile(r"^\+?\d{7,14}$")      # fits VARCHAR(15) incl. the '+'
INT_MAX = 2_147_483_647
MONEY_MAX = Decimal("99999999.99")           # DECIMAL(10,2)


def is_blank(value: Any) -> bool:
    return value is None or (isinstance(value, str) and not value.strip())


def clean_text(value: Any, *, max_len: int | None = None) -> str:
    text = str(value).strip()
    if max_len is not None and len(text) > max_len:
        raise ValueError(f"must be at most {max_len} characters (currently {len(text)})")
    return text


def clean_email(value: Any, *, max_len: int = 100) -> str:
    text = clean_text(value, max_len=max_len)
    if not EMAIL_RE.match(text):
        raise ValueError("is not a valid email address (expected name@domain.com)")
    return text.lower()


def clean_phone(value: Any) -> str:
    text = re.sub(r"[\s\-().]", "", str(value))
    if not PHONE_RE.match(text):
        raise ValueError("is not a valid phone number (7-14 digits, optional leading +)")
    return text


def clean_int(value: Any, *, minimum: int = 0, maximum: int = INT_MAX) -> int:
    if isinstance(value, bool):
        raise ValueError("must be a whole number")
    if isinstance(value, float):
        if not value.is_integer():
            raise ValueError("must be a whole number")
        value = int(value)
    try:
        number = int(str(value).strip())
    except (TypeError, ValueError):
        raise ValueError("must be a whole number") from None
    if number < minimum:
        raise ValueError(f"must be {minimum} or more")
    if number > maximum:
        raise ValueError(f"must not exceed {maximum}")
    return number


def clean_decimal(value: Any, *, positive: bool = False, minimum: Decimal | None = None) -> Decimal:
    try:
        number = Decimal(str(value).strip())
    except (InvalidOperation, ValueError):
        raise ValueError("must be a number") from None
    if not number.is_finite():
        raise ValueError("must be a number")
    if number != number.quantize(Decimal("0.01")):
        raise ValueError("must have at most 2 decimal places")
    number = number.quantize(Decimal("0.01"))
    if positive and number <= 0:
        raise ValueError("must be greater than 0")
    if minimum is not None and number < minimum:
        raise ValueError(f"must be {minimum} or more")
    if number > MONEY_MAX:
        raise ValueError(f"must not exceed {MONEY_MAX}")
    return number


def clean_date(value: Any) -> date:
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    try:
        parsed = datetime.strptime(str(value).strip(), "%Y-%m-%d").date()
    except ValueError:
        raise ValueError("is not a valid date (use YYYY-MM-DD)") from None
    if not (2000 <= parsed.year <= 2100):
        raise ValueError("must be between the years 2000 and 2100")
    return parsed


def clean_choice(value: Any, choices: tuple[str, ...]) -> str:
    text = str(value).strip()
    if text not in choices:
        raise ValueError(f"must be one of: {', '.join(choices)}")
    return text


def clean_fields(spec_fields, raw: dict[str, Any], *, creating: bool) -> dict[str, Any]:
    """Validate ``raw`` against a list of ``Field`` definitions.

    Returns only the cleaned values of fields that are present and allowed in
    this mode. Raises ``ValidationError`` listing *every* problem found.
    """
    cleaned: dict[str, Any] = {}
    problems: list[str] = []
    for f in spec_fields:
        if f.auto or not f.in_form:
            continue
        if not creating and not f.editable:
            continue
        value = raw.get(f.name)
        if is_blank(value):
            if f.required:
                problems.append(f"{f.label} is required.")
            else:
                cleaned[f.name] = None
            continue
        try:
            if f.kind in ("text", "textarea"):
                cleaned[f.name] = clean_text(value, max_len=f.max_len)
            elif f.kind == "email":
                cleaned[f.name] = clean_email(value, max_len=f.max_len or 100)
            elif f.kind == "phone":
                cleaned[f.name] = clean_phone(value)
            elif f.kind == "int":
                cleaned[f.name] = clean_int(value, minimum=int(f.minimum if f.minimum is not None else 0),
                                            maximum=int(f.maximum if f.maximum is not None else INT_MAX))
            elif f.kind == "decimal":
                cleaned[f.name] = clean_decimal(
                    value, positive=f.positive,
                    minimum=Decimal(str(f.minimum)) if f.minimum is not None else None)
            elif f.kind == "date":
                cleaned[f.name] = clean_date(value)
            elif f.kind == "choice":
                cleaned[f.name] = clean_choice(value, f.choices)
            elif f.kind == "fk":
                cleaned[f.name] = clean_int(value, minimum=1)
            else:  # pragma: no cover - programming error
                raise ValueError(f"unsupported field kind {f.kind}")
        except ValueError as exc:
            problems.append(f"{f.label} {exc}.")
    if problems:
        raise ValidationError(problems)
    return cleaned
