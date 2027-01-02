"""Tests for coupon codes: validation rules and the admin pages."""
from decimal import Decimal

import mysql.connector
import pytest
from werkzeug.security import generate_password_hash

from app import create_app
from config import TestConfig
from db import execute, query
from validators import validate_coupon

COUPON = {"code": "SAVE10", "discount_type": "percent", "discount_value": "10", "min_order": "1000",
          "expires_at": "2099-01-31T18:00", "is_active": "1"}


def login(app, client, username, role):
    with app.app_context():
        execute("INSERT INTO users (username, email, password_hash, role) VALUES (%s, %s, %s, %s)",
                (username, f"{username}@example.com", generate_password_hash("Str0ng#Pass"), role))
    client.post("/auth/login", data={"username": username, "password": "Str0ng#Pass"})


@pytest.fixture
def admin(app, client):
    login(app, client, "boss", "admin")
    return client


def rows(app, table="coupons"):
    with app.app_context():
        return query(f"SELECT * FROM {table} ORDER BY id")


def check(**changes):
    form = {k: v for k, v in dict(COUPON, **changes).items() if k != "is_active"}
    return validate_coupon(**form)


# ---------- Validator ----------

def test_valid_coupon_is_cleaned():
    errors, cleaned = check(code=" save10 ", min_order="")
    assert errors == []
    assert cleaned["code"] == "SAVE10"
    assert cleaned["discount_value"] == Decimal("10.00")
    assert cleaned["min_order"] == 0


@pytest.mark.parametrize("changes", [
    {"code": ""}, {"code": "AB"}, {"code": "A" * 21}, {"code": "SAVE 10"}, {"code": "<b>HI</b>"}, {"code": None},
    {"discount_type": "free"}, {"discount_type": None},
    {"discount_value": "0"}, {"discount_value": "0.001"}, {"discount_value": "-5"}, {"discount_value": "90.01"},
    {"discount_value": "abc"}, {"discount_value": "NaN"}, {"discount_value": "Infinity"}, {"discount_value": None},
    {"discount_type": "fixed", "discount_value": "100001", "min_order": "200000"},
    {"discount_type": "fixed", "discount_value": "500", "min_order": "499"},
    {"min_order": "-1"}, {"min_order": "abc"}, {"min_order": "NaN"}, {"min_order": "10000001"},
    {"expires_at": ""}, {"expires_at": "tomorrow"}, {"expires_at": None},
])
def test_bad_values_are_refused(changes):
    errors, _ = check(**changes)
    assert len(errors) == 1


def test_biggest_allowed_discounts():
    assert check(discount_value="90")[0] == []
    assert check(discount_type="fixed", discount_value="500", min_order="500")[0] == []


# ---------- Admin pages ----------

def test_admin_can_create_edit_and_delete(app, admin):
    page = admin.post("/admin/coupons/new", data=dict(COUPON, code="save10"), follow_redirects=True).get_data(as_text=True)
    assert "SAVE10" in page and "10%" in page and "NPR 1,000" in page and "tag-active" in page
    coupon_id = rows(app)[0]["id"]

    form = admin.get(f"/admin/coupons/{coupon_id}/edit").get_data(as_text=True)
    assert 'value="2099-01-31T18:00"' in form and 'value="SAVE10"' in form

    # Same code as before is fine on the same coupon. No is_active = the box was unticked
    changed = {k: v for k, v in COUPON.items() if k != "is_active"}
    changed.update(discount_type="fixed", discount_value="250")
    page = admin.post(f"/admin/coupons/{coupon_id}/edit", data=changed, follow_redirects=True).get_data(as_text=True)
    assert "NPR 250" in page and "tag-off" in page
    assert rows(app)[0]["discount_type"] == "fixed" and not rows(app)[0]["is_active"]

    admin.post(f"/admin/coupons/{coupon_id}/delete")
    assert rows(app) == []
    assert [r["action"] for r in rows(app, "admin_audit_log")] == ["coupon_create", "coupon_update", "coupon_delete"]


def test_expired_coupon_is_labelled(admin):
    page = admin.post("/admin/coupons/new", data=dict(COUPON, expires_at="2020-01-01T00:00"), follow_redirects=True)
    assert "tag-expired" in page.get_data(as_text=True)


def test_duplicate_code_is_refused(app, admin):
    admin.post("/admin/coupons/new", data=COUPON)
    admin.post("/admin/coupons/new", data=dict(COUPON, code="OTHER"))
    page = admin.post("/admin/coupons/new", data=dict(COUPON, code="save10")).get_data(as_text=True)
    assert "already exists" in page
    other_id = rows(app)[1]["id"]
    assert "already exists" in admin.post(f"/admin/coupons/{other_id}/edit", data=COUPON).get_data(as_text=True)
    assert [r["code"] for r in rows(app)] == ["SAVE10", "OTHER"]


def test_bad_form_keeps_what_was_typed(app, admin):
    page = admin.post("/admin/coupons/new", data=dict(COUPON, code='"><script>x', discount_type="fixed"))
    html = page.get_data(as_text=True)
    assert "3-20 letters or numbers" in html
    assert "<script>x" not in html and "&lt;script&gt;x" in html
    assert '<option value="fixed" selected>' in html
    assert rows(app) == []


def test_missing_coupon_is_404(admin):
    assert admin.get("/admin/coupons/999/edit").status_code == 404


def test_customers_and_visitors_are_kept_out(app, client):
    for path in ("/admin/coupons/new", "/admin/coupons/1/delete"):
        assert client.post(path, data=COUPON).status_code == 302      # sent to the login page
    login(app, client, "carol", "customer")
    assert client.get("/admin/coupons").status_code == 403
    for path in ("/admin/coupons/new", "/admin/coupons/1/edit", "/admin/coupons/1/delete"):
        assert client.post(path, data=COUPON).status_code == 403
    assert rows(app) == []


def test_form_without_csrf_token_is_refused(app, admin):
    class CsrfConfig(TestConfig):
        WTF_CSRF_ENABLED = True

    strict = create_app(CsrfConfig).test_client()
    with admin.session_transaction() as old, strict.session_transaction() as new:
        new.update(old)
    assert strict.get("/admin/coupons").status_code == 200
    assert strict.post("/admin/coupons/new", data=COUPON).status_code == 400
    assert rows(app) == []


def test_database_refuses_impossible_discounts(app):
    with app.app_context():
        for kind, value in (("percent", 91), ("percent", 0), ("fixed", -1)):
            with pytest.raises(mysql.connector.Error):
                execute("""INSERT INTO coupons (code, discount_type, discount_value, expires_at)
                           VALUES ('BAD', %s, %s, NOW())""", (kind, value))
