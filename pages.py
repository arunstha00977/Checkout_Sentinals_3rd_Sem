"""Information pages (about, privacy, security) and the contact form."""
from flask import Blueprint, flash, g, redirect, render_template, request, url_for

from db import execute, query
from validators import validate_contact

bp = Blueprint("pages", __name__)

MAX_MESSAGES_PER_HOUR = 5      # per IP address, so the form cannot be used to flood the inbox


@bp.route("/about")
def about():
    return render_template("pages/about.html")


@bp.route("/privacy")
def privacy():
    return render_template("pages/privacy.html")


@bp.route("/security")
def security():
    return render_template("pages/security.html")


@bp.route("/contact", methods=["GET", "POST"])
def contact():
    form = {"name": "", "email": g.user["email"] if g.user else "", "message": ""}
    if request.method == "POST":
        form = {k: request.form.get(k, "").strip() for k in form}
        errors = validate_contact(form["name"], form["email"], form["message"])
        recent = query("""SELECT COUNT(*) AS n FROM contact_messages
                          WHERE ip_address = %s AND created_at > NOW() - INTERVAL 1 HOUR""",
                       (request.remote_addr,), one=True)["n"]
        if not errors and recent >= MAX_MESSAGES_PER_HOUR:
            errors.append("You have sent several messages already. Please try again in an hour.")
        if errors:
            for e in errors:
                flash(e, "danger")
        else:
            execute("INSERT INTO contact_messages (name, email, message, ip_address) VALUES (%s, %s, %s, %s)",
                    (form["name"], form["email"], form["message"], request.remote_addr))
            flash("Message sent. We will reply by email.", "success")
            return redirect(url_for("pages.contact"))
    return render_template("pages/contact.html", form=form)
