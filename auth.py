"""Registration, login, logout and password reset."""
from flask import Blueprint, current_app, flash, g, jsonify, redirect, render_template, request, session, url_for
from flask_wtf.csrf import generate_csrf
from werkzeug.security import check_password_hash, generate_password_hash

import sentinel
from db import execute, query
from password_reset import cancel_reset_links, find_reset, send_reset_link, use_reset
from security import is_safe_next
from security_log import log_event
from validators import validate_new_password, validate_registration

bp = Blueprint("auth", __name__, url_prefix="/auth")


@bp.route("/register", methods=["GET", "POST"])
def register():
    if g.user:
        return redirect(url_for("index"))
    form = {"username": "", "email": ""}
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        confirm = request.form.get("confirm", "")
        form = {"username": username, "email": email}

        if sentinel.is_registration_blocked():
            flash("Too many accounts were created from your network. Please try again later.", "danger")
            return render_template("auth/register.html", form=form), 429

        errors = validate_registration(username, email, password, confirm)
        if not errors and query("SELECT id FROM users WHERE username = %s OR email = %s",
                                (username, email), one=True):
            errors.append("That username or email is already registered.")

        if errors:
            for e in errors:
                flash(e, "danger")
        else:
            execute(
                "INSERT INTO users (username, email, password_hash) VALUES (%s, %s, %s)",
                (username, email, generate_password_hash(password)),
            )
            sentinel.record_registration()
            flash("Your account is ready. Please log in.", "success")
            return redirect(url_for("auth.login"))
    return render_template("auth/register.html", form=form)


@bp.route("/login", methods=["GET", "POST"])
def login():
    if g.user:
        return redirect(url_for("index"))
    username = ""
    if request.method == "POST":
        username = request.form.get("username", "").strip()[:30]
        password = request.form.get("password", "")

        if sentinel.is_ip_blocked():
            flash("Too many failed logins from your network. For everyone's safety, please wait "
                  "a few minutes and try again.", "danger")
            return render_template("auth/login.html", username=username), 429

        if sentinel.is_login_blocked(username):
            flash("Too many wrong passwords. For your safety, this account is paused "
                  "for a few minutes. Please try again later.", "danger")
            return render_template("auth/login.html", username=username), 429

        user = query("SELECT * FROM users WHERE username = %s", (username,), one=True)
        if user and check_password_hash(user["password_hash"], password):
            if user["is_locked"]:
                flash("This account has been locked. Please contact the shop admin.", "danger")
                return render_template("auth/login.html", username=username), 403
            sentinel.record_login(username, True, user["id"])
            cart = session.get("cart")
            session.clear()                     # new session on login (stops session fixation)
            if cart:
                session["cart"] = cart          # keep what they picked before logging in
            session["user_id"] = user["id"]
            session.permanent = True            # expires after PERMANENT_SESSION_LIFETIME
            flash(f"Welcome back, {user['username']}!", "success")
            next_page = request.args.get("next")
            return redirect(next_page if is_safe_next(next_page) else url_for("index"))

        sentinel.record_login(username, False, user["id"] if user else None)
        # Same message whether the username exists or not, so attackers can't find valid usernames
        flash("That username and password do not match. Please try again.", "danger")
    return render_template("auth/login.html", username=username)


@bp.route("/logout", methods=["POST"])
def logout():
    session.clear()
    flash("You have been logged out.", "info")
    return redirect(url_for("index"))


@bp.route("/keep-alive", methods=["POST"])
def keep_alive():
    """Called by main.js when the user clicks "Stay logged in" on the timeout warning.

    Flask sends a fresh session cookie with every response, so this request restarts the 30 minutes.
    """
    if g.user is None:
        return jsonify(error="Your session has ended."), 401
    return jsonify(
        seconds_left=int(current_app.permanent_session_lifetime.total_seconds()),
        csrf_token=generate_csrf(),     # the old token on the page would expire after an hour
    )


@bp.route("/forgot", methods=["GET", "POST"])
def forgot_password():
    if g.user:
        return redirect(url_for("account.change_password"))
    if request.method == "POST":
        send_reset_link(request.form.get("email", "").strip().lower()[:120])
        # Same message whether the account exists or not, so attackers can't find valid emails
        flash("If that email address has an account, a reset link is on its way.", "info")
        return redirect(url_for("auth.login"))
    return render_template("auth/forgot_password.html")


@bp.route("/reset/<token>", methods=["GET", "POST"])
def reset_password(token):
    reset = find_reset(token)
    if reset is None:
        flash("That reset link is not valid any more. Please ask for a new one.", "danger")
        return redirect(url_for("auth.forgot_password"))

    if request.method == "POST":
        password = request.form.get("password", "")
        errors = validate_new_password(password, request.form.get("confirm", ""))
        if errors:
            for e in errors:
                flash(e, "danger")
        elif not use_reset(reset["id"]):
            flash("That reset link has already been used.", "danger")
            return redirect(url_for("auth.forgot_password"))
        else:
            execute("UPDATE users SET password_hash = %s WHERE id = %s",
                    (generate_password_hash(password), reset["user_id"]))
            cancel_reset_links(reset["user_id"])
            log_event("PASSWORD_RESET", username=reset["username"], user_id=reset["user_id"])
            session.clear()
            flash("Your password has been changed. Please log in.", "success")
            return redirect(url_for("auth.login"))
    return render_template("auth/reset_password.html", username=reset["username"])
