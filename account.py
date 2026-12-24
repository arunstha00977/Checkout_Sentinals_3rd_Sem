"""My account: the logged-in customer's own details and last logins."""
from flask import Blueprint, g, render_template

from db import query
from security import login_required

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
