"""The Sentinel: watches logins and orders and raises security alerts.

Rules (limits are set in config.py):
  * Brute force  - too many failed logins for one username in a short time blocks that
                   username for a while and raises a HIGH alert.
  * Password spray - failed logins for many different usernames from one IP address block
                   logins from that address for a while and raise a HIGH alert.
  * Bot sign-ups - too many new accounts from one IP address stops that address from
                   registering more for a while.
  * Large order  - an order above LARGE_ORDER_AMOUNT is flagged (MEDIUM alert).
  * Order burst  - too many orders from one account in a few minutes is flagged (HIGH alert).
  * Access denied - a logged-in customer trying to open an admin page raises a LOW alert.
"""
import logging

from flask import current_app, request

from db import execute, query
from security_log import log_event


def client_ip():
    return request.remote_addr or "unknown"


def raise_alert(alert_type, severity, description, user_id=None, order_id=None):
    level = logging.WARNING if severity == "high" else logging.INFO
    log_event("ALERT", level, type=alert_type, severity=severity, user_id=user_id,
              order_id=order_id, description=description)
    return execute(
        """INSERT INTO security_alerts
               (alert_type, severity, description, user_id, order_id, ip_address)
           VALUES (%s, %s, %s, %s, %s, %s)""",
        (alert_type, severity, description[:255], user_id, order_id, client_ip()),
    )


# ---------- Logins ----------

def recent_failed_logins(username):
    row = query(
        """SELECT COUNT(*) AS n FROM login_attempts
           WHERE username = %s AND success = FALSE
             AND created_at > NOW() - INTERVAL %s MINUTE""",
        (username, current_app.config["LOGIN_WINDOW_MINUTES"]),
        one=True,
    )
    return row["n"]


def is_login_blocked(username):
    return recent_failed_logins(username) >= current_app.config["MAX_FAILED_LOGINS"]


def failed_usernames_from_ip(ip):
    """How many different usernames had a failed login from this IP address recently."""
    row = query(
        """SELECT COUNT(DISTINCT username) AS n FROM login_attempts
           WHERE ip_address = %s AND success = FALSE
             AND created_at > NOW() - INTERVAL %s MINUTE""",
        (ip, current_app.config["LOGIN_WINDOW_MINUTES"]),
        one=True,
    )
    return row["n"]


def is_ip_blocked():
    return failed_usernames_from_ip(client_ip()) >= current_app.config["MAX_FAILED_USERNAMES_PER_IP"]


def check_password_spray():
    """Raise one alert when this IP address has failed on too many different usernames.

    Trying one common password on many accounts never reaches the limit for a single
    username, so the brute-force rule misses it. Counting per IP address catches it.
    """
    minutes = current_app.config["LOGIN_WINDOW_MINUTES"]
    usernames = failed_usernames_from_ip(client_ip())
    if usernames < current_app.config["MAX_FAILED_USERNAMES_PER_IP"]:
        return
    already_raised = query(
        """SELECT id FROM security_alerts
           WHERE alert_type = 'password_spray' AND ip_address = %s
             AND created_at > NOW() - INTERVAL %s MINUTE LIMIT 1""",
        (client_ip(), minutes),
        one=True,
    )
    if not already_raised:
        raise_alert(
            "password_spray", "high",
            f"Failed logins for {usernames} different usernames from one IP address within "
            f"{minutes} minutes. Logins from it temporarily blocked.",
        )


def record_login(username, success, user_id=None):
    execute(
        "INSERT INTO login_attempts (username, ip_address, success) VALUES (%s, %s, %s)",
        (username[:30], client_ip(), success),
    )
    log_event("LOGIN_OK" if success else "LOGIN_FAILED", username=username[:30], user_id=user_id)
    if not success:
        failures = recent_failed_logins(username)
        if failures == current_app.config["MAX_FAILED_LOGINS"]:
            raise_alert(
                "brute_force", "high",
                f"{failures} failed logins for '{username}' within "
                f"{current_app.config['LOGIN_WINDOW_MINUTES']} minutes. Login temporarily blocked.",
                user_id=user_id,
            )
        check_password_spray()


# ---------- Registrations ----------

def is_registration_blocked():
    """True if this visitor's IP address has already created too many accounts recently."""
    row = query(
        """SELECT COUNT(*) AS n FROM registrations
           WHERE ip_address = %s AND created_at > NOW() - INTERVAL %s MINUTE""",
        (client_ip(), current_app.config["REGISTRATION_WINDOW_MINUTES"]),
        one=True,
    )
    return row["n"] >= current_app.config["MAX_REGISTRATIONS_PER_IP"]


def record_registration():
    execute("INSERT INTO registrations (ip_address) VALUES (%s)", (client_ip(),))
    log_event("REGISTER")


# ---------- Orders ----------

def check_order(user_id, order_id, total):
    """Inspect a new order. Returns True if the order should be held as 'flagged'."""
    cfg = current_app.config
    flagged = False

    if total > cfg["LARGE_ORDER_AMOUNT"]:
        raise_alert(
            "large_order", "medium",
            f"Order #{order_id} total NPR {total:,.2f} is above the NPR "
            f"{cfg['LARGE_ORDER_AMOUNT']:,} limit.",
            user_id=user_id, order_id=order_id,
        )
        flagged = True

    recent = query(
        """SELECT COUNT(*) AS n FROM orders
           WHERE user_id = %s AND created_at > NOW() - INTERVAL %s MINUTE""",
        (user_id, cfg["ORDER_WINDOW_MINUTES"]),
        one=True,
    )["n"]
    if recent > cfg["MAX_ORDERS_PER_WINDOW"]:
        raise_alert(
            "order_burst", "high",
            f"{recent} orders from this account in {cfg['ORDER_WINDOW_MINUTES']} minutes "
            f"(order #{order_id}).",
            user_id=user_id, order_id=order_id,
        )
        flagged = True

    return flagged


# ---------- Access control ----------

def record_access_denied(user_id, path):
    raise_alert("access_denied", "low", f"Non-admin tried to open {path[:200]}", user_id=user_id)
