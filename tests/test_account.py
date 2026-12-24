"""Tests for the "My account" page."""
from db import execute
from test_auth import login, make_user


def add_login(app, username, ip, success=True, minutes_ago=0):
    with app.app_context():
        execute(
            """INSERT INTO login_attempts (username, ip_address, success, created_at)
               VALUES (%s, %s, %s, NOW() - INTERVAL %s MINUTE)""",
            (username, ip, success, minutes_ago),
        )


def make_older(app, username):
    """Pretend the account was made 30 days ago, so it can have older logins."""
    with app.app_context():
        execute("UPDATE users SET created_at = NOW() - INTERVAL 30 DAY WHERE username = %s", (username,))


def test_account_page_needs_login(client):
    response = client.get("/account/")
    assert response.status_code == 302
    assert "/auth/login?next=/account/" in response.headers["Location"]


def test_account_page_shows_own_details(app, client):
    make_user(app)
    make_user(app, username="bob", email="bob@example.com")
    login(client)
    page = client.get("/account/").get_data(as_text=True)
    assert "alice@example.com" in page
    assert "0 orders" in page
    assert "bob@example.com" not in page
    assert "scrypt:" not in page                      # the password hash is never sent to the browser


def test_first_login_has_no_earlier_login(app, client):
    make_user(app)
    login(client)
    page = client.get("/account/").get_data(as_text=True)
    assert "from IP address 127.0.0.1" in page
    assert "None yet" in page


def test_account_page_shows_the_last_two_logins(app, client):
    make_user(app)
    make_older(app, "alice")
    add_login(app, "alice", "203.0.113.1", minutes_ago=300)
    add_login(app, "alice", "203.0.113.2", minutes_ago=200)
    login(client)
    page = client.get("/account/").get_data(as_text=True)
    assert page.index("127.0.0.1") < page.index("203.0.113.2")     # newest first
    assert "203.0.113.1" not in page


def test_failed_and_other_peoples_logins_are_not_shown(app, client):
    make_user(app)
    make_older(app, "alice")
    add_login(app, "alice", "203.0.113.8", success=False, minutes_ago=5)
    add_login(app, "bob", "203.0.113.9", minutes_ago=5)
    login(client)
    page = client.get("/account/").get_data(as_text=True)
    assert "203.0.113.8" not in page
    assert "203.0.113.9" not in page


def test_logins_from_before_the_account_existed_are_not_shown(app, client):
    # The username belonged to a deleted account before alice registered it
    add_login(app, "alice", "203.0.113.7", minutes_ago=60)
    make_user(app)
    login(client)
    assert "203.0.113.7" not in client.get("/account/").get_data(as_text=True)


def test_menu_links_to_account_only_when_logged_in(app, client):
    make_user(app)
    assert 'href="/account/"' not in client.get("/").get_data(as_text=True)
    login(client)
    assert 'href="/account/"' in client.get("/").get_data(as_text=True)
