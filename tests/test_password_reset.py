"""Tests for resetting a forgotten password."""
import re

import pytest

from db import execute, query
from password_reset import find_reset, use_reset
from test_auth import GOOD_PASSWORD, login, make_user

NEW_PASSWORD = "N3w#Password"


def ask(client, email="alice@example.com", **kwargs):
    return client.post("/auth/forgot", data={"email": email}, **kwargs)


def reset(client, path, password=NEW_PASSWORD, confirm=None):
    return client.post(path, data={"password": password, "confirm": password if confirm is None else confirm})


def get_link(capsys):
    """The path of the reset link printed in the console, or None if nothing was printed."""
    match = re.search(r"http://127\.0\.0\.1:5000(/auth/reset/\S+)", capsys.readouterr().out)
    return match.group(1) if match else None


def count_resets(app):
    with app.app_context():
        return query("SELECT COUNT(*) AS n FROM password_resets", one=True)["n"]


@pytest.fixture
def link(app, client, capsys):
    """A fresh reset link for alice."""
    make_user(app)
    ask(client)
    return get_link(capsys)


def test_login_page_links_to_the_form(client):
    assert 'href="/auth/forgot"' in client.get("/auth/login").get_data(as_text=True)
    assert client.get("/auth/forgot").status_code == 200


def test_reset_changes_the_password(client, link):
    assert b"alice" in client.get(link).data
    response = reset(client, link)
    assert response.headers["Location"] == "/auth/login"
    assert login(client).status_code == 200                               # old password stops working
    assert login(client, password=NEW_PASSWORD).status_code == 302


def test_only_the_hash_of_the_token_is_stored(app, link):
    token = link.rsplit("/", 1)[1]
    with app.app_context():
        row = query("SELECT token_hash FROM password_resets", one=True)
    assert len(row["token_hash"]) == 64
    assert token not in row["token_hash"]


def test_link_works_only_once(client, link):
    reset(client, link)
    assert reset(client, link, password="An0ther#Pass").headers["Location"] == "/auth/forgot"
    assert login(client, password="An0ther#Pass").status_code == 200
    assert login(client, password=NEW_PASSWORD).status_code == 302


def test_two_requests_at_once_cannot_both_use_a_link(app, link):
    with app.app_context():
        found = find_reset(link.rsplit("/", 1)[1])       # both requests have found the link...
        assert use_reset(found["id"]) is True
        assert use_reset(found["id"]) is False           # ...but only the first can use it


def test_link_expires(app, client, link):
    with app.app_context():
        execute("UPDATE password_resets SET created_at = NOW() - INTERVAL %s MINUTE",
                (app.config["RESET_LINK_MINUTES"] + 1,))
    assert client.get(link).headers["Location"] == "/auth/forgot"
    reset(client, link)
    assert login(client).status_code == 302              # password unchanged


def test_wrong_token_is_refused(client, link):
    assert client.get("/auth/reset/not-a-real-token").headers["Location"] == "/auth/forgot"


@pytest.mark.parametrize("password, confirm, message", [
    ("weak", "weak", b"Password must be at least 8 characters."),
    (NEW_PASSWORD, "Different#123", b"Passwords do not match."),
])
def test_mistakes_are_explained_and_do_not_use_up_the_link(client, link, password, confirm, message):
    assert message in reset(client, link, password, confirm).data
    assert reset(client, link).headers["Location"] == "/auth/login"


def test_unknown_email_gets_the_same_answer(app, client, capsys):
    make_user(app)
    known = ask(client, follow_redirects=True).data
    assert get_link(capsys)
    unknown = ask(client, email="nobody@example.com", follow_redirects=True).data
    assert get_link(capsys) is None
    assert b"If that email address has an account" in known
    assert known == unknown


def test_locked_account_gets_no_link(app, client, capsys):
    make_user(app, locked=True)
    ask(client)
    assert get_link(capsys) is None


def test_link_stops_working_when_the_account_is_locked(app, client, link):
    with app.app_context():
        execute("UPDATE users SET is_locked = TRUE")
    assert reset(client, link).headers["Location"] == "/auth/forgot"


def test_links_per_account_are_limited(app, client, link, capsys):
    for _ in range(app.config["MAX_RESET_LINKS_PER_HOUR"] + 2):
        ask(client)
    assert count_resets(app) == app.config["MAX_RESET_LINKS_PER_HOUR"]


def test_using_one_link_cancels_the_others(client, link, capsys):
    ask(client)
    second = get_link(capsys)
    reset(client, second)
    assert client.get(link).headers["Location"] == "/auth/forgot"


def test_changing_the_password_cancels_open_links(client, link):
    login(client)
    client.post("/account/password", data={
        "current_password": GOOD_PASSWORD, "password": NEW_PASSWORD, "confirm": NEW_PASSWORD})
    assert client.get(link).headers["Location"] == "/auth/forgot"


def test_fake_host_header_does_not_change_the_link(app, client, capsys):
    make_user(app)
    ask(client, headers={"Host": "evil.example"})
    printed = capsys.readouterr().out
    assert "http://127.0.0.1:5000/auth/reset/" in printed
    assert "evil.example" not in printed


def test_only_the_right_account_changes(app, client, link):
    make_user(app, username="bob", email="bob@example.com")
    reset(client, link)
    assert login(client, username="bob").status_code == 302


def test_reset_form_needs_a_csrf_token(app, client, link):
    app.config["WTF_CSRF_ENABLED"] = True
    assert reset(client, link).status_code == 400
