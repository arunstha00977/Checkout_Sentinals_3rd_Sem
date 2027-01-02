"""Tests for the admin audit log: every admin change leaves a record."""
import pytest
from werkzeug.security import generate_password_hash

from db import execute, query


def make_user(app, username, role="customer"):
    with app.app_context():
        return execute(
            "INSERT INTO users (username, email, password_hash, role) VALUES (%s, %s, %s, %s)",
            (username, f"{username}@example.com", generate_password_hash("Str0ng#Pass"), role),
        )


@pytest.fixture
def admin_id(app, client):
    """The test client is logged in as the admin 'boss'."""
    user_id = make_user(app, "boss", role="admin")
    client.post("/auth/login", data={"username": "boss", "password": "Str0ng#Pass"})
    return user_id


def audit_rows(app):
    with app.app_context():
        return query("SELECT * FROM admin_audit_log ORDER BY id")


def only_row(app, action):
    rows = [r for r in audit_rows(app) if r["action"] == action]
    assert len(rows) == 1, rows
    return rows[0]


PRODUCT = {"name": "Laptop Lock", "description": "Steel cable lock.", "price": "1200", "sale_price": "", "stock": "7"}


def test_product_create_update_delete_are_logged(app, client, admin_id):
    client.post("/admin/products/new", data=PRODUCT)
    created = only_row(app, "product_create")
    assert created["admin_id"] == admin_id
    assert created["admin_username"] == "boss"
    assert created["target_type"] == "product"
    assert "Laptop Lock" in created["details"]
    product_id = created["target_id"]

    client.post(f"/admin/products/{product_id}/edit", data=dict(PRODUCT, stock="3"))
    assert "stock 3" in only_row(app, "product_update")["details"]

    client.post(f"/admin/products/{product_id}/delete")
    deleted = only_row(app, "product_delete")
    assert deleted["target_id"] == product_id
    assert deleted["details"] == "Laptop Lock"


def test_invalid_product_form_is_not_logged(app, client, admin_id):
    client.post("/admin/products/new", data=dict(PRODUCT, name=""))
    assert audit_rows(app) == []


def test_sale_actions_are_logged(app, client, admin_id):
    client.post("/admin/sales/new", data={"title": "New Year Sale", "tagline": "",
                                          "starts_at": "2027-01-01T00:00", "ends_at": "2027-01-05T00:00"})
    created = only_row(app, "sale_create")
    assert "New Year Sale" in created["details"]
    client.post(f"/admin/sales/{created['target_id']}/delete")
    assert only_row(app, "sale_delete")["details"] == "New Year Sale"


def test_category_actions_are_logged(app, client, admin_id):
    client.post("/admin/categories", data={"name": "Travel", "description": ""})
    category_id = only_row(app, "category_create")["target_id"]
    client.post(f"/admin/categories/{category_id}/edit", data={"name": "Trips", "description": ""})
    assert only_row(app, "category_update")["details"] == "Trips"
    client.post(f"/admin/categories/{category_id}/delete")
    assert only_row(app, "category_delete")["details"] == "Trips"


def test_message_actions_are_logged(app, client, admin_id):
    client.post("/contact", data={"name": "Asha", "email": "asha@example.com", "message": "Is this in stock?"})
    client.post("/admin/messages/1/status", data={"status": "done"})
    assert only_row(app, "message_status")["details"] == "new -> done"
    client.post("/admin/messages/1/delete")
    assert only_row(app, "message_delete")["details"] == "from Asha (asha@example.com)"


def test_alert_actions_are_logged(app, client, admin_id):
    client.post("/admin/alerts/new", data={"severity": "low", "description": "Phishing email reported"})
    created = only_row(app, "alert_create")
    alert_id = created["target_id"]
    client.post(f"/admin/alerts/{alert_id}", data={"status": "resolved", "severity": "medium", "admin_notes": ""})
    assert only_row(app, "alert_update")["details"] == "status open -> resolved, severity low -> medium"
    client.post(f"/admin/alerts/{alert_id}/delete")
    assert "Phishing email reported" in only_row(app, "alert_delete")["details"]


def test_order_status_change_is_logged(app, client, admin_id):
    customer = make_user(app, "carol")
    with app.app_context():
        order_id = execute(
            """INSERT INTO orders (user_id, full_name, phone, shipping_address, payment_method, total)
               VALUES (%s, 'Carol Gurung', '9812345678', 'Ward 2, Pokhara', 'cod', 500)""",
            (customer,),
        )
    client.post(f"/admin/orders/{order_id}", data={"status": "shipped"})
    row = only_row(app, "order_status")
    assert row["target_id"] == order_id
    assert row["details"] == "pending -> shipped"


def test_role_change_and_lock_are_logged(app, client, admin_id):
    user_id = make_user(app, "dave")
    client.post(f"/admin/users/{user_id}/update", data={"role": "admin", "is_locked": "1"})
    row = only_row(app, "user_update")
    assert row["details"] == "dave: role customer -> admin, locked False -> True"


def test_user_delete_is_logged_with_name_kept(app, client, admin_id):
    user_id = make_user(app, "erin")
    client.post(f"/admin/users/{user_id}/delete")
    row = only_row(app, "user_delete")
    assert row["details"] == "erin (erin@example.com)"
    with app.app_context():
        assert query("SELECT id FROM users WHERE id = %s", (user_id,), one=True) is None


def test_blocked_self_delete_is_not_logged(app, client, admin_id):
    client.post(f"/admin/users/{admin_id}/delete")
    assert audit_rows(app) == []


def test_record_survives_the_admin_account_being_deleted(app, client, admin_id):
    client.post("/admin/products/new", data=PRODUCT)
    with app.app_context():
        execute("DELETE FROM users WHERE id = %s", (admin_id,))
    row = only_row(app, "product_create")
    assert row["admin_id"] is None            # the link is gone...
    assert row["admin_username"] == "boss"    # ...but we still know who did it


def test_customers_cannot_make_admin_changes_or_log_entries(app, client):
    make_user(app, "frank")
    client.post("/auth/login", data={"username": "frank", "password": "Str0ng#Pass"})
    response = client.post("/admin/products/new", data=PRODUCT)
    assert response.status_code in (302, 403)
    assert audit_rows(app) == []
