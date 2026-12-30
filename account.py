"""My account: the logged-in customer's own details, login history, password and deletion."""
from flask import Blueprint, flash, g, redirect, render_template, request, session, url_for
from werkzeug.security import check_password_hash, generate_password_hash

import sentinel
from db import execute, query
from password_reset import cancel_reset_links
from security import login_required
from validators import validate_password_change

bp = Blueprint("account", __name__, url_prefix="/account")

LOGIN_HISTORY_LIMIT = 50      # how many attempts the login history page shows


@bp.route("/")
@login_required
def profile():
    # The id comes from the session, never from the URL, so nobody can open another person's page
    user = query("SELECT id, username, email, role, created_at FROM users WHERE id = %s",
                 (g.user["id"],), one=True)
    # The newest successful login is normally the current one, so the one before it is shown too.
    # created_at check: a deleted account's old logins must not show for someone who reuses the name.
    logins = query(
        """SELECT ip_address, created_at FROM login_attempts
           WHERE username = %s AND success = TRUE AND created_at >= %s
           ORDER BY id DESC LIMIT 2""",
        (user["username"], user["created_at"]),
    )
    order_count = query("SELECT COUNT(*) AS n FROM orders WHERE user_id = %s", (user["id"],), one=True)["n"]
    return render_template(
        "account/profile.html",
        user=user,
        order_count=order_count,
        latest_login=logins[0] if logins else None,
        previous_login=logins[1] if len(logins) > 1 else None,
    )


@bp.route("/logins")
@login_required
def login_history():
    # Same rules as on the account page: only this user, and nothing from before the account existed
    user = query("SELECT username, created_at FROM users WHERE id = %s", (g.user["id"],), one=True)
    attempts = query(
        """SELECT ip_address, success, created_at FROM login_attempts
           WHERE username = %s AND created_at >= %s
           ORDER BY id DESC LIMIT %s""",
        (user["username"], user["created_at"], LOGIN_HISTORY_LIMIT),
    )
    return render_template("account/login_history.html", attempts=attempts, limit=LOGIN_HISTORY_LIMIT)


def check_current_password(password):
    """Return None if the password is right, or (message, status code) if it is not.

    Wrong guesses here count as failed logins, so someone who finds this computer
    still logged in cannot keep guessing the current password.
    """
    if sentinel.is_login_blocked(g.user["username"]):
        return ("Too many wrong passwords. For your safety, please wait a few minutes "
                "and try again."), 429
    user = query("SELECT password_hash FROM users WHERE id = %s", (g.user["id"],), one=True)
    if not check_password_hash(user["password_hash"], password):
        sentinel.record_login(g.user["username"], False, g.user["id"])
        return "Your current password is not correct.", 200
    return None


@bp.route("/password", methods=["GET", "POST"])
@login_required
def change_password():
    if request.method == "POST":
        current = request.form.get("current_password", "")
        password = request.form.get("password", "")
        confirm = request.form.get("confirm", "")

        problem = check_current_password(current)
        if problem:
            message, status = problem
            flash(message, "danger")
            return render_template("account/change_password.html"), status

        errors = validate_password_change(current, password, confirm)
        if errors:
            for e in errors:
                flash(e, "danger")
        else:
            execute("UPDATE users SET password_hash = %s WHERE id = %s",
                    (generate_password_hash(password), g.user["id"]))
            cancel_reset_links(g.user["id"])
            flash("Your password has been changed.", "success")
            return redirect(url_for("account.profile"))
    return render_template("account/change_password.html")


def delete_blocker():
    """Return the reason this account cannot be deleted yet, or None if it can."""
    if g.user["role"] == "admin":
        admins = query("SELECT COUNT(*) AS n FROM users WHERE role = 'admin' AND is_locked = FALSE", one=True)["n"]
        if admins <= 1:
            return "You are the only admin. Make someone else an admin before you delete this account."
    # Deleting a user also deletes their orders, so nothing may be waiting to be shipped
    active = query("SELECT COUNT(*) AS n FROM orders WHERE user_id = %s AND status IN ('pending', 'flagged')",
                   (g.user["id"],), one=True)["n"]
    if active:
        return "You have an order that has not been shipped yet. Cancel it, or wait until it is shipped."
    return None


@bp.route("/delete", methods=["GET", "POST"])
@login_required
def delete_account():
    blocker = delete_blocker()
    status = 200
    if request.method == "POST" and not blocker:      # the page itself shows the blocker
        problem = check_current_password(request.form.get("current_password", ""))
        if problem:
            message, status = problem
            flash(message, "danger")
        else:
            # The id comes from the session, so nobody can delete another person's account.
            # Their orders go too (ON DELETE CASCADE). Security alerts stay for the admins.
            execute("DELETE FROM users WHERE id = %s", (g.user["id"],))
            session.clear()
            flash("Your account has been deleted.", "info")
            return redirect(url_for("index"))
    return render_template("account/delete_account.html", blocker=blocker), status
