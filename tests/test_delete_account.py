"""Tests for the "Delete my account" page."""
import pytest

from db import execute, query
from test_auth import GOOD_PASSWORD, login, make_user


def delete(client, password=GOOD_PASSWORD, **extra):
    return client.post("/account/delete", data={"current_password": password, **extra})


def usernames(app):
    with app.app_context():
        return [row["username"] for row in query("SELECT username FROM users ORDER BY id")]


def add_order(app, user_id, status):
    with app.app_context():
        return execute(
            """INSERT INTO orders (user_id, full_name, phone, shipping_address, payment_method, total, status)
               VALUES (%s, 'Alice Rai', '9812345678', 'Dillibazar, Kathmandu', 'cod', 350, %s)""",
            (user_id, status),
        )


def make_admin(app, username):
    with app.app_context():
        execute("UPDATE users SET role = 'admin' WHERE username = %s", (username,))


@pytest.fixture
def alice_id(app, client):
    """Alice's user id. The test client is logged in as her."""
    user_id = make_user(app)
    login(client)
    return user_id


def test_delete_needs_login(client):
    for response in (client.get("/account/delete"), client.post("/account/delete")):
        assert response.status_code == 302
        assert "/auth/login" in response.headers["Location"]


def test_account_page_links_to_the_form(client, alice_id):
    assert 'href="/account/delete"' in client.get("/account/").get_data(as_text=True)
    assert b'name="current_password"' in client.get("/account/delete").data


def test_opening_the_page_deletes_nothing(app, client, alice_id):
    client.get("/account/delete?current_password=" + GOOD_PASSWORD)
    assert usernames(app) == ["alice"]


def test_right_password_deletes_the_account_and_logs_out(app, client, alice_id):
    response = delete(client)
    assert response.status_code == 302
    assert b"Your account has been deleted." in client.get("/").data
    assert usernames(app) == []
    assert client.get("/account/").status_code == 302     # logged out
    assert login(client).status_code == 200               # login form again: the account is gone


def test_other_devices_are_logged_out(app, client, alice_id):
    phone = app.test_client()
    login(phone)
    assert phone.get("/account/").status_code == 200
    delete(client)
    assert phone.get("/account/").status_code == 302


@pytest.mark.parametrize("password", ["Wrong#123", ""])
def test_wrong_password_deletes_nothing(app, client, alice_id, password):
    assert b"Your current password is not correct." in delete(client, password).data
    assert usernames(app) == ["alice"]


def test_only_your_own_account_is_deleted(app, client, alice_id):
    bob_id = make_user(app, username="bob", email="bob@example.com")
    delete(client, id=bob_id, user_id=bob_id, username="bob")     # forged fields are ignored
    assert usernames(app) == ["bob"]


def test_guessing_the_password_is_blocked(app, client, alice_id):
    for _ in range(app.config["MAX_FAILED_LOGINS"]):
        delete(client, "Wrong#123")
    assert delete(client).status_code == 429              # even the right password has to wait
    assert usernames(app) == ["alice"]


@pytest.mark.parametrize("status", ["pending", "flagged"])
def test_unshipped_order_stops_the_delete(app, client, alice_id, status):
    add_order(app, alice_id, status)
    assert b"has not been shipped yet" in delete(client).data
    assert usernames(app) == ["alice"]


def test_finished_orders_are_deleted_but_alerts_stay(app, client, alice_id):
    order_id = add_order(app, alice_id, "shipped")
    add_order(app, alice_id, "cancelled")
    with app.app_context():
        execute("""INSERT INTO security_alerts (alert_type, description, user_id, order_id)
                   VALUES ('large_order', 'Big order', %s, %s)""", (alice_id, order_id))
    delete(client)
    assert usernames(app) == []
    with app.app_context():
        assert query("SELECT id FROM orders") == []
        alerts = query("SELECT description, user_id, order_id FROM security_alerts")
    assert alerts == [{"description": "Big order", "user_id": None, "order_id": None}]


def test_only_admin_cannot_delete_their_account(app, client, alice_id):
    make_admin(app, "alice")
    assert b"You are the only admin." in delete(client).data
    assert usernames(app) == ["alice"]


def test_admin_can_leave_when_there_is_another_admin(app, client, alice_id):
    make_user(app, username="bob", email="bob@example.com")
    make_admin(app, "alice")
    make_admin(app, "bob")
    delete(client)
    assert usernames(app) == ["bob"]


def test_delete_needs_csrf_token(app, client, alice_id):
    app.config["WTF_CSRF_ENABLED"] = True
    assert delete(client).status_code == 400
    assert usernames(app) == ["alice"]
