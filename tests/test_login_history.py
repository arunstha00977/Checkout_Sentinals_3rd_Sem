"""Tests for the "Login history" page."""
from account import LOGIN_HISTORY_LIMIT
from test_account import add_login, make_older
from test_auth import login, make_user


def history(client):
    return client.get("/account/logins").get_data(as_text=True)


def test_login_history_needs_login(client):
    response = client.get("/account/logins")
    assert response.status_code == 302
    assert "/auth/login" in response.headers["Location"]


def test_account_page_links_to_history(app, client):
    make_user(app)
    login(client)
    assert 'href="/account/logins"' in client.get("/account/").get_data(as_text=True)


def test_shows_successes_and_failures_newest_first(app, client):
    make_user(app)
    login(client, password="Wrong#123")
    login(client)
    page = history(client)
    assert page.count("127.0.0.1") == 2
    assert page.index("tag-success") < page.index("tag-failed")
    assert "Wrong password" in page


def test_other_peoples_attempts_are_not_shown(app, client):
    make_user(app)
    make_older(app, "alice")
    add_login(app, "bob", "203.0.113.9", minutes_ago=5)
    add_login(app, "bob", "203.0.113.8", success=False, minutes_ago=5)
    login(client)
    # A username in the URL is ignored: the page only uses the session
    page = client.get("/account/logins?username=bob&id=2").get_data(as_text=True)
    assert "203.0.113." not in page


def test_attempts_from_before_the_account_existed_are_not_shown(app, client):
    add_login(app, "alice", "203.0.113.7", minutes_ago=60)
    make_user(app)
    login(client)
    assert "203.0.113.7" not in history(client)


def test_only_the_newest_attempts_are_listed(app, client):
    make_user(app)
    make_older(app, "alice")
    add_login(app, "alice", "203.0.113.1", minutes_ago=500)
    for _ in range(LOGIN_HISTORY_LIMIT):
        add_login(app, "alice", "203.0.113.2", minutes_ago=100)
    login(client)
    page = history(client)
    assert "203.0.113.1<" not in page
    assert page.count("<time ") == LOGIN_HISTORY_LIMIT
