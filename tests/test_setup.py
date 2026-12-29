"""Checks that the test setup itself works: test database, test client and basic pages."""
from app import create_app
from config import TestConfig
from db import query


def test_app_uses_the_test_database(app):
    assert app.config["TESTING"] is True
    assert app.config["DB_NAME"] == TestConfig.DB_NAME
    assert app.config["DB_NAME"] != "checkout_sentinels"


def test_test_database_has_the_sample_products(app):
    with app.app_context():
        row = query("SELECT COUNT(*) AS total FROM products", one=True)
    assert row["total"] >= 5


def test_each_test_starts_with_a_fresh_database(app):
    # If an earlier test left a user behind, this count would not be zero
    with app.app_context():
        row = query("SELECT COUNT(*) AS total FROM users", one=True)
    assert row["total"] == 0


def test_homepage_loads(client):
    response = client.get("/")
    assert response.status_code == 200
    assert b"<html" in response.data


def test_security_headers_are_sent(client):
    response = client.get("/")
    assert response.headers["X-Frame-Options"] == "DENY"
    assert response.headers["X-Content-Type-Options"] == "nosniff"
    assert "default-src 'self'" in response.headers["Content-Security-Policy"]


def test_unknown_page_shows_friendly_404(client):
    response = client.get("/this-page-does-not-exist")
    assert response.status_code == 404
    assert b"Page not found" in response.data


def test_post_without_csrf_token_is_rejected(app):
    class CsrfOnConfig(TestConfig):
        WTF_CSRF_ENABLED = True

    csrf_app = create_app(CsrfOnConfig)
    response = csrf_app.test_client().post("/auth/login", data={"username": "x", "password": "y"})
    assert response.status_code == 400
    assert b"Form expired" in response.data


def test_client_fixture_can_post_forms(client):
    # CSRF is off in TestConfig, so a wrong login reaches the login code and gets the normal error
    response = client.post("/auth/login", data={"username": "nobody", "password": "Wrong#123"})
    assert response.status_code == 200
    assert b"That username and password do not match" in response.data
