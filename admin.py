"""Admin panel. Every route here needs the 'admin' role (role-based access control)."""
from flask import Blueprint, abort, flash, redirect, render_template, request, url_for

from db import execute, query
from security import admin_required
from validators import validate_product

bp = Blueprint("admin", __name__, url_prefix="/admin")


@bp.route("/")
@admin_required
def dashboard():
    stats = {
        "users": query("SELECT COUNT(*) AS n FROM users", one=True)["n"],
        "products": query("SELECT COUNT(*) AS n FROM products", one=True)["n"],
    }
    return render_template("admin/dashboard.html", stats=stats)


# ---------- Products CRUD ----------

@bp.route("/products")
@admin_required
def products():
    rows = query("SELECT * FROM products ORDER BY id DESC")
    return render_template("admin/products.html", products=rows)


@bp.route("/products/new", methods=["GET", "POST"])
@admin_required
def product_create():
    product = {"name": "", "description": "", "price": "", "stock": ""}
    if request.method == "POST":
        errors, product = validate_product(request.form.get("name"), request.form.get("description"),
                                           request.form.get("price"), request.form.get("stock"))
        if errors:
            for e in errors:
                flash(e, "danger")
            product = request.form
        else:
            execute("INSERT INTO products (name, description, price, stock) VALUES (%s, %s, %s, %s)",
                    (product["name"], product["description"], product["price"], product["stock"]))
            flash(f"Product '{product['name']}' added.", "success")
            return redirect(url_for("admin.products"))
    return render_template("admin/product_form.html", product=product, editing=False)


@bp.route("/products/<int:product_id>/edit", methods=["GET", "POST"])
@admin_required
def product_edit(product_id):
    product = query("SELECT * FROM products WHERE id = %s", (product_id,), one=True)
    if product is None:
        abort(404)
    if request.method == "POST":
        errors, cleaned = validate_product(request.form.get("name"), request.form.get("description"),
                                           request.form.get("price"), request.form.get("stock"))
        if errors:
            for e in errors:
                flash(e, "danger")
            product = dict(request.form, id=product_id)
        else:
            execute("UPDATE products SET name = %s, description = %s, price = %s, stock = %s WHERE id = %s",
                    (cleaned["name"], cleaned["description"], cleaned["price"], cleaned["stock"], product_id))
            flash("Product updated.", "success")
            return redirect(url_for("admin.products"))
    return render_template("admin/product_form.html", product=product, editing=True)


@bp.route("/products/<int:product_id>/delete", methods=["POST"])
@admin_required
def product_delete(product_id):
    execute("DELETE FROM products WHERE id = %s", (product_id,))
    flash("Product deleted.", "info")
    return redirect(url_for("admin.products"))


# ---------- Sentinel security alerts CRUD ----------

ALERT_TYPES = ("brute_force", "large_order", "order_burst", "access_denied", "manual")
SEVERITIES = ("low", "medium", "high")


@bp.route("/alerts")
@admin_required
def alerts():
    status = request.args.get("status", "open")
    if status not in ("open", "resolved", "all"):
        status = "open"
    sql = """SELECT a.*, u.username FROM security_alerts a
             LEFT JOIN users u ON u.id = a.user_id"""
    params = ()
    if status != "all":
        sql += " WHERE a.status = %s"
        params = (status,)
    sql += " ORDER BY FIELD(a.severity, 'high', 'medium', 'low'), a.created_at DESC"
    return render_template("admin/alerts.html", alerts=query(sql, params), status=status)


@bp.route("/alerts/new", methods=["GET", "POST"])
@admin_required
def alert_create():
    form = {"severity": "medium", "description": ""}
    if request.method == "POST":
        form = {"severity": request.form.get("severity", ""),
                "description": request.form.get("description", "").strip()}
        errors = []
        if form["severity"] not in SEVERITIES:
            errors.append("Choose a valid severity.")
        if not 5 <= len(form["description"]) <= 255:
            errors.append("Description must be 5-255 characters.")
        if errors:
            for e in errors:
                flash(e, "danger")
        else:
            execute("""INSERT INTO security_alerts (alert_type, severity, description, ip_address)
                       VALUES ('manual', %s, %s, %s)""",
                    (form["severity"], form["description"], request.remote_addr))
            flash("Alert recorded.", "success")
            return redirect(url_for("admin.alerts"))
    return render_template("admin/alert_form.html", form=form, severities=SEVERITIES)


@bp.route("/alerts/<int:alert_id>", methods=["GET", "POST"])
@admin_required
def alert_detail(alert_id):
    alert = query("""SELECT a.*, u.username FROM security_alerts a
                     LEFT JOIN users u ON u.id = a.user_id WHERE a.id = %s""", (alert_id,), one=True)
    if alert is None:
        abort(404)
    if request.method == "POST":
        status = request.form.get("status")
        severity = request.form.get("severity")
        notes = request.form.get("admin_notes", "").strip()
        if status not in ("open", "resolved") or severity not in SEVERITIES or len(notes) > 2000:
            flash("Invalid values.", "danger")
        else:
            execute("UPDATE security_alerts SET status = %s, severity = %s, admin_notes = %s WHERE id = %s",
                    (status, severity, notes, alert_id))
            flash("Alert updated.", "success")
            return redirect(url_for("admin.alerts"))
    return render_template("admin/alert_detail.html", alert=alert, severities=SEVERITIES)


@bp.route("/alerts/<int:alert_id>/delete", methods=["POST"])
@admin_required
def alert_delete(alert_id):
    execute("DELETE FROM security_alerts WHERE id = %s", (alert_id,))
    flash("Alert deleted.", "info")
    return redirect(url_for("admin.alerts"))
