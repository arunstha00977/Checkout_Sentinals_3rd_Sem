"""Password reset links: create them, check them and use them up.

The token in the link is a long random value that works like a temporary password, so:
  * the database only keeps its SHA-256 hash (a leaked table is useless to an attacker),
  * it stops working after RESET_LINK_MINUTES,
  * it works once, and using one link also cancels the customer's other links.

A real shop would email the link. For this demo it is printed in the Flask console.
"""
import hashlib
import secrets

from flask import current_app, url_for

from db import execute, get_db, query
from security_log import log_event


def hash_token(token):
    # A fast hash is fine here: unlike a password, a 256-bit random token cannot be guessed
    return hashlib.sha256(token.encode()).hexdigest()


def send_reset_link(email):
    """Print a reset link for this email address. Does nothing if no link may be sent."""
    user = query("SELECT id, username FROM users WHERE email = %s AND is_locked = FALSE", (email,), one=True)
    if user is None:
        return
    recent = query(
        """SELECT COUNT(*) AS n FROM password_resets
           WHERE user_id = %s AND created_at > NOW() - INTERVAL 1 HOUR""",
        (user["id"],), one=True)["n"]
    if recent >= current_app.config["MAX_RESET_LINKS_PER_HOUR"]:
        return      # stops someone flooding a customer with reset emails

    token = secrets.token_urlsafe(32)
    execute("INSERT INTO password_resets (user_id, token_hash) VALUES (%s, %s)",
            (user["id"], hash_token(token)))
    log_event("PASSWORD_RESET_REQUESTED", username=user["username"], user_id=user["id"])   # never log the token

    # The address comes from our settings, not from the request. The browser sends the Host
    # header, so an attacker could fake it to make the link point to their own site.
    link = current_app.config["SITE_URL"].rstrip("/") + url_for("auth.reset_password", token=token)
    print(f"\n--- Password reset link for {user['username']} "
          f"(works for {current_app.config['RESET_LINK_MINUTES']} minutes) ---\n{link}\n", flush=True)


def find_reset(token):
    """Return the reset (with its user_id and username) if the link still works, or None."""
    return query(
        """SELECT r.id, r.user_id, u.username FROM password_resets r
           JOIN users u ON u.id = r.user_id
           WHERE r.token_hash = %s AND r.used_at IS NULL AND u.is_locked = FALSE
             AND r.created_at > NOW() - INTERVAL %s MINUTE""",
        (hash_token(token), current_app.config["RESET_LINK_MINUTES"]),
        one=True,
    )


def use_reset(reset_id):
    """Mark a link as used. Returns False if another request used it first."""
    cursor = get_db().cursor()
    cursor.execute("UPDATE password_resets SET used_at = NOW() WHERE id = %s AND used_at IS NULL", (reset_id,))
    changed = cursor.rowcount
    cursor.close()
    return changed == 1


def cancel_reset_links(user_id):
    """Stop all of a customer's unused links, because their password has just changed."""
    execute("UPDATE password_resets SET used_at = NOW() WHERE user_id = %s AND used_at IS NULL", (user_id,))
