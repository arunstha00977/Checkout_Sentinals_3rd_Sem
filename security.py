"""Login and role checks used by the routes."""
from functools import wraps
from urllib.parse import urlsplit

from flask import abort, flash, g, redirect, request, session, url_for

from db import query
from sentinel import record_access_denied


def load_logged_in_user():
    """Runs before every request: put the current user (or None) on g.user."""
    user_id = session.get("user_id")
    g.user = None
    if user_id is not None:
        user = query("SELECT id, username, email, role, is_locked FROM users WHERE id = %s",
                     (user_id,), one=True)
        if user is None or user["is_locked"]:
            session.clear()       # account deleted or locked by an admin: log them out
        else:
            g.user = user


def login_required(view):
    """Protected route: only logged-in users."""
    @wraps(view)
    def wrapped(*args, **kwargs):
        if g.user is None:
            flash("Please log in to continue.", "warning")
            # after a form post, come back to the page the form was on (its own address only accepts POST)
            back = request.path if request.method == "GET" else urlsplit(request.referrer or "").path
            return redirect(url_for("auth.login", next=back or None))
        return view(*args, **kwargs)
    return wrapped


def admin_required(view):
    """Role-based access: only admins."""
    @wraps(view)
    @login_required
    def wrapped(*args, **kwargs):
        if g.user["role"] != "admin":
            record_access_denied(g.user["id"], request.path)
            abort(403)
        return view(*args, **kwargs)
    return wrapped


def is_safe_next(target):
    """Only allow redirects to pages on this site (stops open-redirect attacks)."""
    return bool(target) and target.startswith("/") and not target.startswith("//") and "\\" not in target
