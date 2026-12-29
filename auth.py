"""Registration, login and logout."""
from flask import Blueprint, flash, g, redirect, render_template, request, session, url_for
from werkzeug.security import check_password_hash, generate_password_hash

import sentinel
from db import execute, query
from security import is_safe_next
from validators import validate_registration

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
