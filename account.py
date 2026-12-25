"""My account: the logged-in customer's own details, last logins and password."""
from flask import Blueprint, flash, g, redirect, render_template, request, url_for
from werkzeug.security import check_password_hash, generate_password_hash

import sentinel
from db import execute, query
from security import login_required
from validators import validate_password_change

bp = Blueprint("account", __name__, url_prefix="/account")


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


@bp.route("/password", methods=["GET", "POST"])
@login_required
def change_password():
    if request.method == "POST":
        current = request.form.get("current_password", "")
        password = request.form.get("password", "")
        confirm = request.form.get("confirm", "")

        # Wrong guesses here count as failed logins, so someone who finds this computer
        # still logged in cannot keep guessing the current password
        if sentinel.is_login_blocked(g.user["username"]):
            flash("Too many wrong passwords. For your safety, please wait a few minutes "
                  "and try again.", "danger")
            return render_template("account/change_password.html"), 429

        user = query("SELECT password_hash FROM users WHERE id = %s", (g.user["id"],), one=True)
        if not check_password_hash(user["password_hash"], current):
            sentinel.record_login(g.user["username"], False, g.user["id"])
            flash("Your current password is not correct.", "danger")
            return render_template("account/change_password.html")

        errors = validate_password_change(current, password, confirm)
        if errors:
            for e in errors:
                flash(e, "danger")
        else:
            execute("UPDATE users SET password_hash = %s WHERE id = %s",
                    (generate_password_hash(password), g.user["id"]))
            flash("Your password has been changed.", "success")
            return redirect(url_for("account.profile"))
    return render_template("account/change_password.html")
