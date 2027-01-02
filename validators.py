"""Server-side input validation.

The browser checks forms too (HTML attributes and JavaScript), but an attacker can skip
the browser, so every value is checked again here before it reaches the database.
"""
import re
from datetime import datetime
from decimal import Decimal, InvalidOperation

# \Z means the very end of the text ($ would also allow a hidden line break after it)
USERNAME_RE = re.compile(r"^[A-Za-z0-9_]{3,30}\Z")
EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[A-Za-z]{2,}\Z")
PHONE_RE = re.compile(r"^(98|97)[0-9]{8}\Z")      # Nepali mobile number, digits 0-9 only
COUPON_RE = re.compile(r"^[A-Z0-9]{3,20}\Z")
NAME_RE = re.compile(r"^[A-Za-z][A-Za-z .'-]{1,99}\Z")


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


def validate_new_password(password, confirm):
    errors = password_problems(password or "")
    if password != confirm:
        errors.append("Passwords do not match.")
    return errors


def validate_password_change(current, password, confirm):
    """Check the new password. The route has already checked that the current one is right."""
    errors = password_problems(password or "")
    if password == current:
        errors.append("Your new password must be different from the current one.")
    if password != confirm:
        errors.append("Passwords do not match.")
    return errors


def validate_product(name, description, price, stock, sale_price=""):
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
    sale_price = (sale_price or "").strip() or None      # empty means "not in the sale"
    if sale_price is not None:
        try:
            sale_price = Decimal(sale_price).quantize(Decimal("0.01"))
            if sale_price <= 0 or (price is not None and sale_price >= price):
                raise InvalidOperation
        except InvalidOperation:
            errors.append("Sale price must be above 0 and lower than the normal price.")
            sale_price = None
    try:
        stock = int(stock)
        if stock < 0 or stock > 100000:
            raise ValueError
    except (TypeError, ValueError):
        errors.append("Stock must be a whole number between 0 and 100,000.")
        stock = None
    return errors, {"name": name, "description": description, "price": price,
                    "sale_price": sale_price, "stock": stock}


def validate_sale(title, tagline, starts_at, ends_at):
    """Return (errors, cleaned_values). The dates come from <input type="datetime-local">."""
    errors = []
    title, tagline = (title or "").strip(), (tagline or "").strip()
    if not 3 <= len(title) <= 60:
        errors.append("Sale name must be 3-60 characters.")
    if len(tagline) > 160:
        errors.append("Short description must be 160 characters or less.")
    try:
        starts_at = datetime.strptime(starts_at or "", "%Y-%m-%dT%H:%M")
        ends_at = datetime.strptime(ends_at or "", "%Y-%m-%dT%H:%M")
        if ends_at <= starts_at:
            errors.append("The sale must end after it starts.")
    except ValueError:
        errors.append("Choose a start and an end date.")
    return errors, {"title": title, "tagline": tagline, "starts_at": starts_at, "ends_at": ends_at}


def validate_coupon(code, discount_type, discount_value, min_order, expires_at):
    """Return (errors, cleaned_values). Codes are saved in capitals, so save10 and SAVE10 are the same."""
    errors = []
    code = (code or "").strip().upper()
    if not COUPON_RE.match(code):
        errors.append("Code must be 3-20 letters or numbers, with no spaces.")
    if discount_type not in ("percent", "fixed"):
        errors.append("Choose a discount type.")
    try:
        discount_value = Decimal(discount_value).quantize(Decimal("0.01"))
        # 90% is the limit, so a typing mistake can never make an order free
        highest = Decimal("90") if discount_type == "percent" else Decimal("100000")
        if not 0 < discount_value <= highest:
            raise InvalidOperation
    except (InvalidOperation, TypeError, ValueError):
        errors.append("Discount must be above 0, and at most 90 percent or NPR 100,000.")
        discount_value = None
    try:
        min_order = Decimal((min_order or "").strip() or "0").quantize(Decimal("0.01"))    # empty means no minimum
        if not 0 <= min_order <= Decimal("10000000"):
            raise InvalidOperation
    except InvalidOperation:
        errors.append("Minimum order must be a number between 0 and 10,000,000.")
        min_order = None
    if discount_type == "fixed" and discount_value is not None and min_order is not None and min_order < discount_value:
        errors.append("The minimum order must be at least as much as the discount.")
    try:
        expires_at = datetime.strptime(expires_at or "", "%Y-%m-%dT%H:%M")
    except ValueError:
        errors.append("Choose an expiry date.")
        expires_at = None
    return errors, {"code": code, "discount_type": discount_type, "discount_value": discount_value,
                    "min_order": min_order, "expires_at": expires_at}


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


def validate_contact(name, email, message):
    errors = []
    if not 2 <= len(name or "") <= 100:
        errors.append("Enter your name.")
    if not EMAIL_RE.match(email or "") or len(email) > 120:
        errors.append("Enter a valid email address.")
    if not 10 <= len(message or "") <= 2000:
        errors.append("Message must be 10-2000 characters.")
    return errors


def validate_category(name, description):
    """Return (errors, cleaned_values)."""
    name, description = (name or "").strip(), (description or "").strip()
    errors = []
    if not 2 <= len(name) <= 40:
        errors.append("Category name must be 2-40 characters.")
    if len(description) > 120:
        errors.append("Description must be 120 characters or less.")
    return errors, {"name": name, "description": description}


def parse_quantity(value, maximum=99):
    """Return an int between 1 and maximum, or None if the value is not valid."""
    try:
        qty = int(value)
    except (TypeError, ValueError):
        return None
    return qty if 1 <= qty <= maximum else None
