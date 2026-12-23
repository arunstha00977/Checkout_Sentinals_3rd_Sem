"""Tests for validators.py: good input is accepted, bad input is rejected with a clear message.

These tests call the validator functions directly, so they need no page and no database.
"""
from datetime import datetime
from decimal import Decimal

import pytest

from validators import (parse_quantity, password_problems, validate_checkout, validate_product,
                        validate_registration, validate_sale)

GOOD_PASSWORD = "Strong#123"


# ---------- Passwords ----------

def test_strong_password_has_no_problems():
    assert password_problems(GOOD_PASSWORD) == []


@pytest.mark.parametrize("password, problem", [
    ("Ab#1234", "Password must be at least 8 characters."),       # 7 characters
    ("strong#123", "Password needs an uppercase letter."),
    ("STRONG#123", "Password needs a lowercase letter."),
    ("Strong#abc", "Password needs a number."),
    ("Strong1234", "Password needs a symbol, like ! or @."),
])
def test_password_missing_one_rule(password, problem):
    assert password_problems(password) == [problem]


def test_password_with_exactly_8_characters_is_allowed():
    assert password_problems("Abc#1234") == []


def test_empty_password_breaks_every_rule():
    assert len(password_problems("")) == 5


# ---------- Registration ----------

def test_valid_registration():
    assert validate_registration("sita_01", "sita@example.com", GOOD_PASSWORD, GOOD_PASSWORD) == []


@pytest.mark.parametrize("username", ["abc", "a" * 30, "User_99"])
def test_valid_usernames(username):
    assert validate_registration(username, "a@example.com", GOOD_PASSWORD, GOOD_PASSWORD) == []


@pytest.mark.parametrize("username", [
    "", None, "ab", "a" * 31, "has space", "semi;colon", "' OR 1=1 --", "<script>", "newline\n",
])
def test_invalid_usernames(username):
    errors = validate_registration(username, "a@example.com", GOOD_PASSWORD, GOOD_PASSWORD)
    assert errors == ["Username must be 3-30 letters, numbers or underscores."]


@pytest.mark.parametrize("email", [
    "", None, "no-at-sign.com", "two@@example.com", "a@nodot", "a b@example.com", "a@example.com\n",
    "a" * 109 + "@example.com",      # 121 characters, the limit is 120
])
def test_invalid_emails(email):
    errors = validate_registration("sita_01", email, GOOD_PASSWORD, GOOD_PASSWORD)
    assert errors == ["Enter a valid email address."]


def test_email_with_exactly_120_characters_is_allowed():
    email = "a" * 108 + "@example.com"
    assert validate_registration("sita_01", email, GOOD_PASSWORD, GOOD_PASSWORD) == []


def test_passwords_must_match():
    errors = validate_registration("sita_01", "sita@example.com", GOOD_PASSWORD, "Different#123")
    assert errors == ["Passwords do not match."]


# ---------- Products ----------

def test_valid_product_is_cleaned():
    errors, product = validate_product("  USB Key  ", "  Safe login  ", "1500.5", "10", "1200")
    assert errors == []
    assert product == {"name": "USB Key", "description": "Safe login", "price": Decimal("1500.50"),
                       "sale_price": Decimal("1200.00"), "stock": 10}


def test_empty_sale_price_means_not_on_sale():
    errors, product = validate_product("USB Key", "", "1500", "10", "")
    assert errors == []
    assert product["sale_price"] is None


@pytest.mark.parametrize("name", ["", None, "A", "   A   ", "a" * 101])
def test_invalid_product_names(name):
    errors, _ = validate_product(name, "", "100", "1")
    assert errors == ["Product name must be 2-100 characters."]


def test_product_description_limit():
    assert validate_product("USB Key", "a" * 1000, "100", "1")[0] == []
    assert validate_product("USB Key", "a" * 1001, "100", "1")[0] == ["Description must be 1000 characters or less."]


@pytest.mark.parametrize("price", ["0", "0.01", "10000000"])
def test_valid_prices(price):
    errors, product = validate_product("USB Key", "", price, "1")
    assert errors == []
    assert product["price"] == Decimal(price)


@pytest.mark.parametrize("price", ["", None, "abc", "-1", "10000000.01", "NaN", "Infinity"])
def test_invalid_prices(price):
    errors, product = validate_product("USB Key", "", price, "1")
    assert errors == ["Price must be a number between 0 and 10,000,000."]
    assert product["price"] is None


@pytest.mark.parametrize("sale_price", ["0", "-5", "100", "150", "abc", "NaN", "Infinity"])
def test_sale_price_must_be_lower_than_the_price(sale_price):
    errors, product = validate_product("USB Key", "", "100", "1", sale_price)
    assert errors == ["Sale price must be above 0 and lower than the normal price."]
    assert product["sale_price"] is None


@pytest.mark.parametrize("stock", ["", None, "abc", "-1", "1.5", "100001"])
def test_invalid_stock(stock):
    errors, product = validate_product("USB Key", "", "100", stock)
    assert errors == ["Stock must be a whole number between 0 and 100,000."]
    assert product["stock"] is None


@pytest.mark.parametrize("stock", ["0", "100000"])
def test_stock_limits_are_allowed(stock):
    errors, product = validate_product("USB Key", "", "100", stock)
    assert errors == []
    assert product["stock"] == int(stock)


# ---------- Sales ----------

def test_valid_sale_is_cleaned():
    errors, sale = validate_sale("  Year-End Sale ", " Big savings ", "2026-12-23T09:00", "2026-12-31T18:30")
    assert errors == []
    assert sale == {"title": "Year-End Sale", "tagline": "Big savings",
                    "starts_at": datetime(2026, 12, 23, 9, 0), "ends_at": datetime(2026, 12, 31, 18, 30)}


@pytest.mark.parametrize("title", ["", None, "ab", "a" * 61])
def test_invalid_sale_names(title):
    errors, _ = validate_sale(title, "", "2026-12-23T09:00", "2026-12-31T18:30")
    assert errors == ["Sale name must be 3-60 characters."]


def test_sale_tagline_limit():
    errors, _ = validate_sale("Year-End Sale", "a" * 161, "2026-12-23T09:00", "2026-12-31T18:30")
    assert errors == ["Short description must be 160 characters or less."]


@pytest.mark.parametrize("ends_at", ["2026-12-23T09:00", "2026-12-22T09:00"])    # same time, day before
def test_sale_must_end_after_it_starts(ends_at):
    errors, _ = validate_sale("Year-End Sale", "", "2026-12-23T09:00", ends_at)
    assert errors == ["The sale must end after it starts."]


@pytest.mark.parametrize("starts_at", ["", None, "tomorrow", "2026-02-30T09:00", "2026-12-23"])
def test_invalid_sale_dates(starts_at):
    errors, _ = validate_sale("Year-End Sale", "", starts_at, "2026-12-31T18:30")
    assert errors == ["Choose a start and an end date."]


# ---------- Checkout ----------

GOOD_NAME, GOOD_PHONE, GOOD_ADDRESS = "Sita Sharma", "9812345678", "Dillibazar, Kathmandu"


@pytest.mark.parametrize("payment_method", ["cod", "esewa", "khalti"])
def test_valid_checkout(payment_method):
    assert validate_checkout(GOOD_NAME, GOOD_PHONE, GOOD_ADDRESS, payment_method) == []


@pytest.mark.parametrize("full_name", ["", None, "A", "Sita123", "<b>Sita</b>", "a" * 101])
def test_invalid_full_names(full_name):
    errors = validate_checkout(full_name, GOOD_PHONE, GOOD_ADDRESS, "cod")
    assert errors == ["Enter your full name (letters only)."]


@pytest.mark.parametrize("phone", [
    "", None, "9612345678", "981234567", "98123456789", "98-1234567", "98१२३४५६७८",   # last one: Nepali digits
])
def test_invalid_phone_numbers(phone):
    errors = validate_checkout(GOOD_NAME, phone, GOOD_ADDRESS, "cod")
    assert errors == ["Enter a 10-digit mobile number starting with 98 or 97."]


@pytest.mark.parametrize("address", ["", None, "Too short", "a" * 256])
def test_invalid_addresses(address):
    errors = validate_checkout(GOOD_NAME, GOOD_PHONE, address, "cod")
    assert errors == ["Shipping address must be 10-255 characters."]


@pytest.mark.parametrize("payment_method", ["", None, "card", "COD"])
def test_invalid_payment_methods(payment_method):
    errors = validate_checkout(GOOD_NAME, GOOD_PHONE, GOOD_ADDRESS, payment_method)
    assert errors == ["Choose a valid payment method."]


def test_empty_checkout_form_reports_every_field():
    assert len(validate_checkout("", "", "", "")) == 4


# ---------- Cart quantity ----------

@pytest.mark.parametrize("value, expected", [("1", 1), ("99", 99), (5, 5)])
def test_valid_quantities(value, expected):
    assert parse_quantity(value) == expected


@pytest.mark.parametrize("value", ["0", "-1", "100", "1.5", "abc", "", None])
def test_invalid_quantities(value):
    assert parse_quantity(value) is None


def test_quantity_can_have_a_custom_maximum():
    assert parse_quantity("5", maximum=5) == 5
    assert parse_quantity("6", maximum=5) is None
