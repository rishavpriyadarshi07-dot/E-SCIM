"""Input validation (application level) - T01-T03, T10 and friends."""
from decimal import Decimal

import pytest

from database.errors import ValidationError
from services import entities as E
from services import validators as V


def test_missing_required_customer_fields_rejected(count):
    before = count("CUSTOMER")
    with pytest.raises(ValidationError) as exc:
        E.customers.create({"Name": "  ", "Email": ""})
    assert any("Name is required" in m for m in exc.value.messages)
    assert any("Email is required" in m for m in exc.value.messages)
    assert count("CUSTOMER") == before


def test_duplicate_email_rejected_case_insensitively(count):
    before = count("CUSTOMER")
    with pytest.raises(ValidationError, match="already in use"):
        E.customers.create({"Name": "Dup", "Email": "AARAV@email.com"})
    assert count("CUSTOMER") == before


def test_negative_or_zero_product_price_rejected(count):
    before = count("PRODUCT")
    for bad in ("-5", "0", "-0.01"):
        with pytest.raises(ValidationError, match="greater than 0"):
            E.products.create({"Product_Name": "Bad", "Price": bad, "Category_ID": 1, "Seller_ID": 1})
    assert count("PRODUCT") == before


def test_invalid_foreign_key_rejected():
    with pytest.raises(ValidationError, match="does not exist"):
        E.products.create({"Product_Name": "X", "Price": "10", "Category_ID": 999, "Seller_ID": 1})


@pytest.mark.parametrize("email", ["plain", "a@b", "a@@b.com", "a b@c.com", "@x.com", ""])
def test_bad_emails(email):
    with pytest.raises(ValueError):
        V.clean_email(email)


def test_good_email_is_lowercased():
    assert V.clean_email("  Test@Example.COM ") == "test@example.com"


@pytest.mark.parametrize("phone", ["12", "abcdefghij", "98765-4321x", "+" + "9" * 15])
def test_bad_phones(phone):
    with pytest.raises(ValueError):
        V.clean_phone(phone)


def test_phone_formatting_is_stripped():
    assert V.clean_phone("+91 98765-43210") == "+919876543210"


@pytest.mark.parametrize("value", ["abc", "1.5", "", "-1"])
def test_bad_quantities(value):
    with pytest.raises(ValueError):
        V.clean_int(value, minimum=0)


@pytest.mark.parametrize("value", ["2026-02-30", "31/12/2026", "", "1999-01-01", "tomorrow"])
def test_bad_dates(value):
    with pytest.raises(ValueError):
        V.clean_date(value)


def test_decimal_rules():
    assert V.clean_decimal("10.5", positive=True) == Decimal("10.50")
    with pytest.raises(ValueError):
        V.clean_decimal("1.234")
    with pytest.raises(ValueError):
        V.clean_decimal("NaN")
    with pytest.raises(ValueError):
        V.clean_decimal("1e12")


def test_invalid_status_choice_rejected():
    with pytest.raises(ValueError):
        V.clean_choice("Bogus", E.ORDER_STATUSES)


def test_review_rating_range():
    for bad in (0, 6, "x"):
        with pytest.raises(ValidationError):
            E.reviews.create({"Customer_ID": 1, "Product_ID": 101, "Rating": bad, "Review_Date": "2026-10-16"})


def test_review_requires_verified_purchase():
    from database.errors import BusinessRuleError
    with pytest.raises(BusinessRuleError, match="verified purchase"):
        E.reviews.create({"Customer_ID": 6, "Product_ID": 102, "Rating": 5, "Review_Date": "2026-10-16"})


def test_order_without_items_rejected(count):
    from services import order_service
    before = count("ORDERS")
    with pytest.raises(ValidationError, match="at least one item"):
        order_service.place_order(1, [], 1)
    assert count("ORDERS") == before
