"""Tests for the session timeout warning and the "Stay logged in" request."""
from datetime import timedelta

import pytest
from werkzeug.security import generate_password_hash

from db import execute

PASSWORD = "Str0ng!pass"


@pytest.fixture
def user(app):
    with app.app_context():
        execute("INSERT INTO users (username, email, password_hash) VALUES (%s, %s, %s)",
                ("sita", "sita@example.com", generate_password_hash(PASSWORD)))


def log_in(client):
    return client.post("/auth/login", data={"username": "sita", "password": PASSWORD})


def test_warning_is_only_on_pages_for_logged_in_users(client, user):
    assert b'id="timeout-warning"' not in client.get("/").data
    log_in(client)
    page = client.get("/").get_data(as_text=True)
    assert 'id="timeout-warning"' in page
    assert 'data-seconds-left="1800"' in page
    assert 'data-warn-seconds="120"' in page


def test_keep_alive_renews_the_session_cookie(client, user):
    log_in(client)
    response = client.post("/auth/keep-alive")
    assert response.status_code == 200
    assert response.json["seconds_left"] == 1800
    assert response.json["csrf_token"]
    assert "session=" in response.headers["Set-Cookie"]
    assert "Expires=" in response.headers["Set-Cookie"]


def test_keep_alive_needs_a_login(client):
    assert client.post("/auth/keep-alive").status_code == 401


def test_keep_alive_only_accepts_post(client, user):
    log_in(client)
    assert client.get("/auth/keep-alive").status_code == 405


def test_keep_alive_needs_a_csrf_token(app, client, user):
    log_in(client)
    app.config["WTF_CSRF_ENABLED"] = True
    assert client.post("/auth/keep-alive").status_code == 400


def test_keep_alive_cannot_bring_back_an_expired_session(app, client, user):
    log_in(client)
    app.config["PERMANENT_SESSION_LIFETIME"] = timedelta(seconds=-1)   # the cookie is now too old
    assert client.post("/auth/keep-alive").status_code == 401


def test_login_page_explains_the_timeout(client):
    message = b"You were logged out because you were away"
    assert message in client.get("/auth/login?timeout=1").data
    assert message not in client.get("/auth/login").data
