"""Tests for the password spraying rule: one IP address failing on many different usernames."""
from db import execute, query
from test_auth import login, make_user

ATTACKER_IP = "203.0.113.9"
OTHER_IP = "198.51.100.7"


def login_from(client, ip, username, password="Wrong#Pass1"):
    return client.post("/auth/login", data={"username": username, "password": password},
                       environ_base={"REMOTE_ADDR": ip})


def spray(app, client, ip=ATTACKER_IP, count=None):
    """Fail one login for each of several different usernames, all from the same IP address."""
    if count is None:
        count = app.config["MAX_FAILED_USERNAMES_PER_IP"]
    return [login_from(client, ip, f"victim{n}") for n in range(count)]


def spray_alerts(app):
    with app.app_context():
        return query("SELECT * FROM security_alerts WHERE alert_type = 'password_spray' ORDER BY id")


def test_spray_raises_one_high_alert(app, client):
    responses = spray(app, client)
    assert all(r.status_code == 200 for r in responses)

    alerts = spray_alerts(app)
    assert len(alerts) == 1
    assert alerts[0]["severity"] == "high"
    assert alerts[0]["ip_address"] == ATTACKER_IP
    assert "5 different usernames" in alerts[0]["description"]


def test_ip_is_blocked_even_with_the_correct_password(app, client):
    make_user(app)
    spray(app, client)
    response = login_from(client, ATTACKER_IP, "alice", "Str0ng#Pass")
    assert response.status_code == 429
    assert b"Too many failed logins from your network" in response.data
    with client.session_transaction() as sess:
        assert "user_id" not in sess
    assert len(spray_alerts(app)) == 1


def test_other_ip_addresses_can_still_log_in(app, client):
    make_user(app)
    spray(app, client)
    assert login_from(client, OTHER_IP, "alice", "Str0ng#Pass").status_code == 302


def test_one_username_below_the_limit_is_allowed(app, client):
    make_user(app)
    spray(app, client, count=app.config["MAX_FAILED_USERNAMES_PER_IP"] - 1)
    assert spray_alerts(app) == []
    assert login_from(client, ATTACKER_IP, "alice", "Str0ng#Pass").status_code == 302


def test_same_username_many_times_is_not_a_spray(app, client):
    # That is the brute-force rule's job, and it blocks the username, not the IP address
    make_user(app)
    for _ in range(app.config["MAX_FAILED_LOGINS"] + 1):
        login_from(client, ATTACKER_IP, "victim")
    assert spray_alerts(app) == []
    assert login_from(client, ATTACKER_IP, "alice", "Str0ng#Pass").status_code == 302


def test_failures_from_different_ips_are_not_added_together(app, client):
    limit = app.config["MAX_FAILED_USERNAMES_PER_IP"]
    for n in range(limit):
        login_from(client, f"203.0.113.{n + 1}", f"victim{n}")
    assert spray_alerts(app) == []


def test_successful_logins_do_not_count(app, client):
    with app.app_context():
        for n in range(app.config["MAX_FAILED_USERNAMES_PER_IP"]):
            execute("INSERT INTO login_attempts (username, ip_address, success) VALUES (%s, %s, TRUE)",
                    (f"student{n}", ATTACKER_IP))
    login_from(client, ATTACKER_IP, "victim")
    assert spray_alerts(app) == []


def test_block_ends_after_the_time_window(app, client):
    make_user(app)
    spray(app, client)
    with app.app_context():
        execute("UPDATE login_attempts SET created_at = NOW() - INTERVAL %s MINUTE",
                (app.config["LOGIN_WINDOW_MINUTES"] + 1,))
    assert login_from(client, ATTACKER_IP, "alice", "Str0ng#Pass").status_code == 302


def test_logged_in_user_failing_on_the_password_page_does_not_repeat_the_alert(app, client):
    make_user(app)
    customer = app.test_client()
    login(customer)                         # logs in from 127.0.0.1 before the attack starts
    spray(app, client, ip="127.0.0.1")
    customer.post("/account/password", data={
        "current_password": "Wrong#Pass1", "password": "N3w#Passw0rd", "confirm": "N3w#Passw0rd"})
    assert len(spray_alerts(app)) == 1


def test_admin_sees_the_alert(app, client):
    admin_id = make_user(app, username="boss", email="boss@example.com")
    with app.app_context():
        execute("UPDATE users SET role = 'admin' WHERE id = %s", (admin_id,))
    spray(app, client)
    login_from(client, OTHER_IP, "boss", "Str0ng#Pass")
    page = client.get("/admin/alerts")
    assert page.status_code == 200
    assert b"password spray" in page.data
    assert ATTACKER_IP.encode() in page.data
