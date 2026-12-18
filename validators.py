"""Server-side input validation.

The browser checks forms too (HTML attributes and JavaScript), but an attacker can skip
the browser, so every value is checked again here before it reaches the database.
"""
import re
from decimal import Decimal, InvalidOperation

USERNAME_RE = re.compile(r"^[A-Za-z0-9_]{3,30}$")
EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[A-Za-z]{2,}$")
PHONE_RE = re.compile(r"^(98|97)\d{8}$")          # Nepali mobile number
NAME_RE = re.compile(r"^[A-Za-z][A-Za-z .'-]{1,99}$")


def password_problems(password):
    """Return a list of reasons the password is too weak (empty list = strong enough)."""
    problems = []
    if len(password) < 8:
        problems.append("Password must be at least 8 characters.")
    if not re.search(r"[A-Z]", password):
        problems.append("Password needs an uppercase letter.")
    if not re.search(r"[a-z]", password):
        problems.append("Password needs a lowercase letter.")
    if not re.search(r"\d", password):
        problems.append("Password needs a number.")
    if not re.search(r"[^A-Za-z0-9]", password):
        problems.append("Password needs a symbol, like ! or @.")
    return problems


def validate_registration(username, email, password, confirm):
    errors = []
    if not USERNAME_RE.match(username or ""):
        errors.append("Username must be 3-30 letters, numbers or underscores.")
    if not EMAIL_RE.match(email or "") or len(email) > 120:
        errors.append("Enter a valid email address.")
    errors.extend(password_problems(password or ""))
    if password != confirm:
        errors.append("Passwords do not match.")
    return errors


def validate_product(name, description, price, stock):
    """Return (errors, cleaned_values)."""
    errors = []
    name = (name or "").strip()
    description = (description or "").strip()
    if not 2 <= len(name) <= 100:
        errors.append("Product name must be 2-100 characters.")
    if len(description) > 1000:
        errors.append("Description must be 1000 characters or less.")
    try:
        price = Decimal(price)
        if price < 0 or price > Decimal("10000000"):
            raise InvalidOperation
        price = price.quantize(Decimal("0.01"))
    except (InvalidOperation, TypeError, ValueError):
        errors.append("Price must be a number between 0 and 10,000,000.")
        price = None
    try:
        stock = int(stock)
        if stock < 0 or stock > 100000:
            raise ValueError
    except (TypeError, ValueError):
        errors.append("Stock must be a whole number between 0 and 100,000.")
        stock = None
    return errors, {"name": name, "description": description, "price": price, "stock": stock}


def validate_checkout(full_name, phone, address, payment_method):
    errors = []
    if not NAME_RE.match((full_name or "").strip()):
        errors.append("Enter your full name (letters only).")
    if not PHONE_RE.match((phone or "").strip()):
        errors.append("Enter a 10-digit mobile number starting with 98 or 97.")
    if not 10 <= len((address or "").strip()) <= 255:
        errors.append("Shipping address must be 10-255 characters.")
    if payment_method not in ("cod", "esewa", "khalti"):
        errors.append("Choose a valid payment method.")
    return errors


def parse_quantity(value, maximum=99):
    """Return an int between 1 and maximum, or None if the value is not valid."""
    try:
        qty = int(value)
    except (TypeError, ValueError):
        return None
    return qty if 1 <= qty <= maximum else None
