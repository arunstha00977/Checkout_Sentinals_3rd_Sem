"""Tests for the "Change password" page."""
import pytest

from db import query
from test_auth import GOOD_PASSWORD, login, make_user

NEW_PASSWORD = "N3w#Password"


def change(client, current=GOOD_PASSWORD, password=NEW_PASSWORD, confirm=None):
    return client.post("/account/password", data={
        "current_password": current,
        "password": password,
        "confirm": password if confirm is None else confirm,
    }, follow_redirects=True)


def stored_hash(app, username="alice"):
    with app.app_context():
        return query("SELECT password_hash FROM users WHERE username = %s", (username,), one=True)["password_hash"]


@pytest.fixture
def alice(app, client):
    """The test client, logged in as alice."""
    make_user(app)
    login(client)
    return client


def test_change_password_needs_login(client):
    for response in (client.get("/account/password"), client.post("/account/password")):
        assert response.status_code == 302
        assert "/auth/login" in response.headers["Location"]


def test_account_page_links_to_the_form(alice):
    assert 'href="/account/password"' in alice.get("/account/").get_data(as_text=True)
    assert alice.get("/account/password").status_code == 200


def test_new_password_works_and_old_one_stops(app, alice):
    assert b"Your password has been changed." in change(alice).data
    assert NEW_PASSWORD not in stored_hash(app)       # stored as a hash, not plain text
    alice.post("/auth/logout")
    assert login(alice).status_code == 200            # old password: login form shown again
    assert login(alice, password=NEW_PASSWORD).status_code == 302


def test_only_your_own_password_changes(app, alice):
    make_user(app, username="bob", email="bob@example.com")
    before = stored_hash(app, "bob")
    alice.post("/account/password", data={
        "current_password": GOOD_PASSWORD, "password": NEW_PASSWORD, "confirm": NEW_PASSWORD,
        "username": "bob", "id": "2",                 # forged fields are ignored
    })
    assert stored_hash(app, "bob") == before


@pytest.mark.parametrize("fields, message", [
    ({"current": "Wrong#123"}, b"Your current password is not correct."),
    ({"current": ""}, b"Your current password is not correct."),
    ({"password": "weakpass"}, b"Password needs an uppercase letter."),
    ({"password": ""}, b"Password must be at least 8 characters."),
    ({"confirm": "Different#123"}, b"Passwords do not match."),
    ({"password": GOOD_PASSWORD}, b"Your new password must be different from the current one."),
])
def test_bad_input_changes_nothing(app, alice, fields, message):
    before = stored_hash(app)
    assert message in change(alice, **fields).data
    assert stored_hash(app) == before


def test_guessing_the_current_password_is_blocked(app, alice):
    before = stored_hash(app)
    for _ in range(app.config["MAX_FAILED_LOGINS"]):
        change(alice, current="Wrong#123")
    assert change(alice).status_code == 429           # even the right password has to wait
    assert stored_hash(app) == before
    with app.app_context():
        alerts = query("SELECT alert_type, severity FROM security_alerts")
    assert alerts == [{"alert_type": "brute_force", "severity": "high"}]


def test_change_password_needs_csrf_token(app, alice):
    app.config["WTF_CSRF_ENABLED"] = True
    before = stored_hash(app)
    assert change(alice).status_code == 400
    assert stored_hash(app) == before
