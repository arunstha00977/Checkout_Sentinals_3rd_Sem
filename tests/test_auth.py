"""Tests for registration, login, logout and the brute-force block."""
from werkzeug.security import generate_password_hash

from db import execute, query

GOOD_PASSWORD = "Str0ng#Pass"


def register(client, username="alice", email="alice@example.com", password=GOOD_PASSWORD, confirm=None):
    return client.post("/auth/register", data={
        "username": username,
        "email": email,
        "password": password,
        "confirm": password if confirm is None else confirm,
    }, follow_redirects=True)


def login(client, username="alice", password=GOOD_PASSWORD):
    return client.post("/auth/login", data={"username": username, "password": password})


def make_user(app, username="alice", email="alice@example.com", password=GOOD_PASSWORD, locked=False):
    with app.app_context():
        return execute(
            "INSERT INTO users (username, email, password_hash, is_locked) VALUES (%s, %s, %s, %s)",
            (username, email, generate_password_hash(password), locked),
        )


# ---------- Registration ----------

def test_register_creates_customer_with_hashed_password(app, client):
    response = register(client)
    assert b"Your account is ready. Please log in." in response.data

    with app.app_context():
        user = query("SELECT * FROM users WHERE username = %s", ("alice",), one=True)
    assert user["email"] == "alice@example.com"
    assert user["role"] == "customer"                 # nobody can sign up as admin
    assert user["password_hash"] != GOOD_PASSWORD     # never stored as plain text
    assert GOOD_PASSWORD not in user["password_hash"]


def test_register_stores_email_in_lowercase(app, client):
    register(client, email="Alice@Example.COM")
    with app.app_context():
        user = query("SELECT email FROM users WHERE username = %s", ("alice",), one=True)
    assert user["email"] == "alice@example.com"


def test_register_rejects_weak_password(app, client):
    response = register(client, password="weakpass")
    assert b"Password needs an uppercase letter." in response.data
    with app.app_context():
        assert query("SELECT COUNT(*) AS n FROM users", one=True)["n"] == 0


def test_register_rejects_mismatched_passwords(app, client):
    response = register(client, confirm="Different#123")
    assert b"Passwords do not match." in response.data
    with app.app_context():
        assert query("SELECT COUNT(*) AS n FROM users", one=True)["n"] == 0


def test_register_rejects_duplicate_username_or_email(app, client):
    make_user(app)
    same_username = register(client, email="other@example.com")
    same_email = register(client, username="alice2", email="ALICE@example.com")
    for response in (same_username, same_email):
        assert b"That username or email is already registered." in response.data
    with app.app_context():
        assert query("SELECT COUNT(*) AS n FROM users", one=True)["n"] == 1


def test_register_role_field_is_ignored(app, client):
    # An attacker adds role=admin to the form in DevTools. The server must not use it.
    client.post("/auth/register", data={
        "username": "mallory", "email": "m@example.com",
        "password": GOOD_PASSWORD, "confirm": GOOD_PASSWORD, "role": "admin",
    })
    with app.app_context():
        user = query("SELECT role FROM users WHERE username = %s", ("mallory",), one=True)
    assert user["role"] == "customer"


def test_sql_injection_in_username_is_rejected(app, client):
    response = register(client, username="x' OR '1'='1")
    assert b"Username must be 3-30 letters" in response.data
    with app.app_context():
        assert query("SELECT COUNT(*) AS n FROM users", one=True)["n"] == 0


# ---------- Login ----------

def test_login_with_correct_password(app, client):
    user_id = make_user(app)
    response = login(client)
    assert response.status_code == 302
    with client.session_transaction() as sess:
        assert sess["user_id"] == user_id
        assert sess.permanent is True                 # session expires after 30 minutes


def test_login_records_successful_attempt(app, client):
    make_user(app)
    login(client)
    with app.app_context():
        row = query("SELECT success FROM login_attempts WHERE username = %s", ("alice",), one=True)
    assert row["success"] == 1


def test_wrong_password_and_unknown_user_get_the_same_message(app, client):
    make_user(app)
    wrong_password = login(client, password="Wrong#Pass1")
    unknown_user = login(client, username="nobody")
    for response in (wrong_password, unknown_user):
        assert response.status_code == 200
        assert b"That username and password do not match" in response.data
    with client.session_transaction() as sess:
        assert "user_id" not in sess


def test_locked_account_cannot_log_in(app, client):
    make_user(app, locked=True)
    response = login(client)
    assert response.status_code == 403
    assert b"This account has been locked" in response.data
    with client.session_transaction() as sess:
        assert "user_id" not in sess


def test_login_replaces_the_old_session(app, client):
    # Session fixation: anything put in the session before login must be thrown away
    make_user(app)
    with client.session_transaction() as sess:
        sess["planted"] = "attacker-value"
    login(client)
    with client.session_transaction() as sess:
        assert "planted" not in sess
        assert "user_id" in sess


def test_login_does_not_redirect_to_other_sites(app, client):
    make_user(app)
    response = client.post("/auth/login?next=https://evil.example.com/",
                           data={"username": "alice", "password": GOOD_PASSWORD})
    assert response.status_code == 302
    assert "evil.example.com" not in response.headers["Location"]


# ---------- Logout ----------

def test_logout_clears_the_session(app, client):
    make_user(app)
    login(client)
    response = client.post("/auth/logout", follow_redirects=True)
    assert b"You have been logged out." in response.data
    with client.session_transaction() as sess:
        assert "user_id" not in sess


def test_logout_needs_post(client):
    # A GET logout could be triggered by an <img> tag on another site
    assert client.get("/auth/logout").status_code == 405


# ---------- Brute-force block ----------

def test_five_failed_logins_block_the_username(app, client):
    make_user(app)
    max_failed = app.config["MAX_FAILED_LOGINS"]
    for _ in range(max_failed):
        assert login(client, password="Wrong#Pass1").status_code == 200

    # Now even the correct password is refused for a while
    response = login(client)
    assert response.status_code == 429
    assert b"this account is paused" in response.data
    with client.session_transaction() as sess:
        assert "user_id" not in sess


def test_brute_force_raises_one_high_alert(app, client):
    make_user(app)
    for _ in range(app.config["MAX_FAILED_LOGINS"] + 2):
        login(client, password="Wrong#Pass1")
    with app.app_context():
        alerts = query("SELECT * FROM security_alerts WHERE alert_type = 'brute_force'")
    assert len(alerts) == 1
    assert alerts[0]["severity"] == "high"
    assert "alice" in alerts[0]["description"]


def test_block_only_affects_that_username(app, client):
    make_user(app)
    make_user(app, username="bob", email="bob@example.com")
    for _ in range(app.config["MAX_FAILED_LOGINS"]):
        login(client, password="Wrong#Pass1")
    assert login(client, username="bob").status_code == 302


def test_old_failed_logins_do_not_count(app, client):
    make_user(app)
    with app.app_context():
        for _ in range(app.config["MAX_FAILED_LOGINS"]):
            execute(
                """INSERT INTO login_attempts (username, ip_address, success, created_at)
                   VALUES ('alice', '127.0.0.1', FALSE, NOW() - INTERVAL %s MINUTE)""",
                (app.config["LOGIN_WINDOW_MINUTES"] + 1,),
            )
    assert login(client).status_code == 302
