"""Tests for the limit on how many accounts one IP address can create."""
from db import execute, query

GOOD_PASSWORD = "Str0ng#Pass"


def register(client, number, ip="203.0.113.5", password=GOOD_PASSWORD, headers=None):
    return client.post("/auth/register", data={
        "username": f"user{number}",
        "email": f"user{number}@example.com",
        "password": password,
        "confirm": password,
    }, environ_overrides={"REMOTE_ADDR": ip}, headers=headers)


def fill_limit(app, client):
    for number in range(app.config["MAX_REGISTRATIONS_PER_IP"]):
        assert register(client, number).status_code == 302


def count_users(app):
    with app.app_context():
        return query("SELECT COUNT(*) AS n FROM users", one=True)["n"]


def test_registration_is_refused_after_the_limit(app, client):
    fill_limit(app, client)
    response = register(client, 99)
    assert response.status_code == 429
    assert b"Too many accounts were created from your network" in response.data
    assert b'value="user99"' in response.data          # the form keeps what was typed
    assert count_users(app) == app.config["MAX_REGISTRATIONS_PER_IP"]


def test_other_ip_addresses_can_still_register(app, client):
    fill_limit(app, client)
    assert register(client, 99, ip="198.51.100.7").status_code == 302


def test_old_registrations_do_not_count(app, client):
    with app.app_context():
        for _ in range(app.config["MAX_REGISTRATIONS_PER_IP"]):
            execute(
                """INSERT INTO registrations (ip_address, created_at)
                   VALUES ('203.0.113.5', NOW() - INTERVAL %s MINUTE)""",
                (app.config["REGISTRATION_WINDOW_MINUTES"] + 1,),
            )
    assert register(client, 1).status_code == 302


def test_mistakes_in_the_form_do_not_count(app, client):
    for number in range(app.config["MAX_REGISTRATIONS_PER_IP"] + 1):
        assert register(client, number, password="weak").status_code == 200
    assert register(client, 1).status_code == 302


def test_deleting_accounts_does_not_reset_the_limit(app, client):
    fill_limit(app, client)
    with app.app_context():
        execute("DELETE FROM users")
    assert register(client, 99).status_code == 429


def test_fake_forwarded_header_does_not_avoid_the_limit(app, client):
    # A bot can send any X-Forwarded-For header it likes, so the app must not trust it
    fill_limit(app, client)
    assert register(client, 99, headers={"X-Forwarded-For": "8.8.8.8"}).status_code == 429


def test_existing_users_can_still_log_in_when_sign_ups_are_blocked(app, client):
    fill_limit(app, client)
    response = client.post("/auth/login", data={"username": "user0", "password": GOOD_PASSWORD},
                           environ_overrides={"REMOTE_ADDR": "203.0.113.5"})
    assert response.status_code == 302
