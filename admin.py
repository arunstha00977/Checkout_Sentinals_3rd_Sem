"""Admin panel. Every route here needs the 'admin' role (role-based access control)."""
from flask import Blueprint, abort, flash, g, redirect, render_template, request, url_for

from audit import TARGET_TYPES, record_admin_action
from db import execute, query
from security import admin_required
from uploads import delete_product_image, save_product_image
from validators import validate_coupon, validate_product, validate_sale

bp = Blueprint("admin", __name__, url_prefix="/admin")


@bp.route("/")
@admin_required
def dashboard():
    stats = {
        "users": query("SELECT COUNT(*) AS n FROM users", one=True)["n"],
        "products": query("SELECT COUNT(*) AS n FROM products", one=True)["n"],
        "orders": query("SELECT COUNT(*) AS n FROM orders", one=True)["n"],
        "flagged": query("SELECT COUNT(*) AS n FROM orders WHERE status = 'flagged'", one=True)["n"],
        "open_alerts": query("SELECT COUNT(*) AS n FROM security_alerts WHERE status = 'open'", one=True)["n"],
        "failed_logins": query("""SELECT COUNT(*) AS n FROM login_attempts
                                  WHERE success = FALSE AND created_at > NOW() - INTERVAL 1 DAY""", one=True)["n"],
    }
    recent_alerts = query("""SELECT * FROM security_alerts WHERE status = 'open'
                             ORDER BY created_at DESC LIMIT 5""")
    return render_template("admin/dashboard.html", stats=stats, recent_alerts=recent_alerts)


# ---------- Products CRUD ----------

@bp.route("/products")
@admin_required
def products():
    rows = query("SELECT * FROM products ORDER BY id DESC")
    return render_template("admin/products.html", products=rows)


def handle_image_upload():
    """Check the optional image field. Returns (error, filename); both None when no file was chosen."""
    file = request.files.get("image")
    if file is None or file.filename == "":
        return None, None
    return save_product_image(file)


@bp.route("/products/new", methods=["GET", "POST"])
@admin_required
def product_create():
    product = {"name": "", "description": "", "price": "", "sale_price": "", "stock": ""}
    if request.method == "POST":
        errors, product = validate_product(request.form.get("name"), request.form.get("description"),
                                           request.form.get("price"), request.form.get("stock"),
                                           request.form.get("sale_price"))
        image_error, image_filename = (None, None) if errors else handle_image_upload()
        if image_error:
            errors.append(image_error)
        if errors:
            for e in errors:
                flash(e, "danger")
            product = request.form
        else:
            new_id = execute("""INSERT INTO products (name, description, price, sale_price, stock, image_filename)
                                VALUES (%s, %s, %s, %s, %s, %s)""",
                             (product["name"], product["description"], product["price"], product["sale_price"],
                              product["stock"], image_filename))
            record_admin_action("product_create", "product", new_id,
                                f"{product['name']}, price {product['price']}, stock {product['stock']}")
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
                                           request.form.get("price"), request.form.get("stock"),
                                           request.form.get("sale_price"))
        image_error, new_image = (None, None) if errors else handle_image_upload()
        if image_error:
            errors.append(image_error)
        if errors:
            for e in errors:
                flash(e, "danger")
            product = dict(request.form, id=product_id, image_filename=product["image_filename"])
        else:
            image_filename = product["image_filename"]
            if new_image or request.form.get("remove_image") == "1":
                delete_product_image(image_filename)    # old file is no longer needed
                image_filename = new_image
            execute("""UPDATE products SET name = %s, description = %s, price = %s, sale_price = %s,
                       stock = %s, image_filename = %s WHERE id = %s""",
                    (cleaned["name"], cleaned["description"], cleaned["price"], cleaned["sale_price"],
                     cleaned["stock"], image_filename, product_id))
            record_admin_action("product_update", "product", product_id,
                                f"{cleaned['name']}, price {cleaned['price']}, stock {cleaned['stock']}")
            flash("Product updated.", "success")
            return redirect(url_for("admin.products"))
    return render_template("admin/product_form.html", product=product, editing=True)


@bp.route("/products/<int:product_id>/delete", methods=["POST"])
@admin_required
def product_delete(product_id):
    product = query("SELECT name, image_filename FROM products WHERE id = %s", (product_id,), one=True)
    execute("DELETE FROM products WHERE id = %s", (product_id,))
    if product:
        delete_product_image(product["image_filename"])
        record_admin_action("product_delete", "product", product_id, product["name"])
    flash("Product deleted.", "info")
    return redirect(url_for("admin.products"))


# ---------- Sales CRUD ----------

@bp.route("/sales")
@admin_required
def sales():
    rows = query("""SELECT *, CASE WHEN NOW() < starts_at THEN 'scheduled'
                                   WHEN NOW() < ends_at THEN 'running'
                                   ELSE 'ended' END AS state
                    FROM sales ORDER BY ends_at DESC""")
    return render_template("admin/sales.html", sales=rows)


@bp.route("/sales/new", methods=["GET", "POST"])
@bp.route("/sales/<int:sale_id>/edit", methods=["GET", "POST"])
@admin_required
def sale_form(sale_id=None):
    sale = {"title": "", "tagline": "", "starts_at": "", "ends_at": ""}
    if sale_id is not None:
        sale = query("SELECT * FROM sales WHERE id = %s", (sale_id,), one=True)
        if sale is None:
            abort(404)
    if request.method == "POST":
        errors, cleaned = validate_sale(request.form.get("title"), request.form.get("tagline"),
                                        request.form.get("starts_at"), request.form.get("ends_at"))
        if errors:
            for e in errors:
                flash(e, "danger")
            sale = request.form
        else:
            values = (cleaned["title"], cleaned["tagline"], cleaned["starts_at"], cleaned["ends_at"])
            details = f"{cleaned['title']}, {cleaned['starts_at']} to {cleaned['ends_at']}"
            if sale_id is None:
                new_id = execute("INSERT INTO sales (title, tagline, starts_at, ends_at) VALUES (%s, %s, %s, %s)",
                                 values)
                record_admin_action("sale_create", "sale", new_id, details)
            else:
                execute("""UPDATE sales SET title = %s, tagline = %s, starts_at = %s, ends_at = %s
                           WHERE id = %s""", values + (sale_id,))
                record_admin_action("sale_update", "sale", sale_id, details)
            flash(f"Sale '{cleaned['title']}' saved.", "success")
            return redirect(url_for("admin.sales"))
    return render_template("admin/sale_form.html", sale=sale, editing=sale_id is not None)


@bp.route("/sales/<int:sale_id>/delete", methods=["POST"])
@admin_required
def sale_delete(sale_id):
    sale = query("SELECT title FROM sales WHERE id = %s", (sale_id,), one=True)
    execute("DELETE FROM sales WHERE id = %s", (sale_id,))
    if sale:
        record_admin_action("sale_delete", "sale", sale_id, sale["title"])
    flash("Sale deleted.", "info")
    return redirect(url_for("admin.sales"))


# ---------- Coupons CRUD ----------

@bp.route("/coupons")
@admin_required
def coupons():
    rows = query("""SELECT *, CASE WHEN expires_at <= NOW() THEN 'expired'
                                   WHEN is_active THEN 'active'
                                   ELSE 'off' END AS state
                    FROM coupons ORDER BY id DESC""")
    return render_template("admin/coupons.html", coupons=rows)


@bp.route("/coupons/new", methods=["GET", "POST"])
@bp.route("/coupons/<int:coupon_id>/edit", methods=["GET", "POST"])
@admin_required
def coupon_form(coupon_id=None):
    coupon = {"code": "", "discount_type": "percent", "discount_value": "", "min_order": "",
              "expires_at": "", "is_active": True}
    if coupon_id is not None:
        coupon = query("SELECT * FROM coupons WHERE id = %s", (coupon_id,), one=True)
        if coupon is None:
            abort(404)
    if request.method == "POST":
        errors, cleaned = validate_coupon(request.form.get("code"), request.form.get("discount_type"),
                                          request.form.get("discount_value"), request.form.get("min_order"),
                                          request.form.get("expires_at"))
        is_active = request.form.get("is_active") == "1"
        # "id <> 0" is true for every coupon, so a new coupon is compared with all of them
        if not errors and query("SELECT id FROM coupons WHERE code = %s AND id <> %s",
                                (cleaned["code"], coupon_id or 0), one=True):
            errors.append("That coupon code already exists.")
        if errors:
            for e in errors:
                flash(e, "danger")
            coupon = dict(request.form, is_active=is_active)
        else:
            values = (cleaned["code"], cleaned["discount_type"], cleaned["discount_value"],
                      cleaned["min_order"], cleaned["expires_at"], is_active)
            details = (f"{cleaned['code']}, {cleaned['discount_type']} {cleaned['discount_value']}, "
                       f"min order {cleaned['min_order']}, expires {cleaned['expires_at']}, "
                       f"{'on' if is_active else 'off'}")
            if coupon_id is None:
                new_id = execute("""INSERT INTO coupons (code, discount_type, discount_value, min_order,
                                                         expires_at, is_active)
                                    VALUES (%s, %s, %s, %s, %s, %s)""", values)
                record_admin_action("coupon_create", "coupon", new_id, details)
            else:
                execute("""UPDATE coupons SET code = %s, discount_type = %s, discount_value = %s,
                           min_order = %s, expires_at = %s, is_active = %s WHERE id = %s""",
                        values + (coupon_id,))
                record_admin_action("coupon_update", "coupon", coupon_id, details)
            flash(f"Coupon '{cleaned['code']}' saved.", "success")
            return redirect(url_for("admin.coupons"))
    return render_template("admin/coupon_form.html", coupon=coupon, editing=coupon_id is not None)


@bp.route("/coupons/<int:coupon_id>/delete", methods=["POST"])
@admin_required
def coupon_delete(coupon_id):
    coupon = query("SELECT code FROM coupons WHERE id = %s", (coupon_id,), one=True)
    execute("DELETE FROM coupons WHERE id = %s", (coupon_id,))
    if coupon:
        record_admin_action("coupon_delete", "coupon", coupon_id, coupon["code"])
    flash("Coupon deleted.", "info")
    return redirect(url_for("admin.coupons"))


# ---------- Security alerts CRUD ----------

ALERT_TYPES = ("brute_force", "password_spray", "large_order", "order_burst", "access_denied", "manual")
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
            new_id = execute("""INSERT INTO security_alerts (alert_type, severity, description, ip_address)
                                VALUES ('manual', %s, %s, %s)""",
                             (form["severity"], form["description"], request.remote_addr))
            record_admin_action("alert_create", "alert", new_id, f"{form['severity']}: {form['description']}")
            flash("Security alert saved.", "success")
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
            flash("Please choose a valid status and severity, and keep notes under 2,000 characters.", "danger")
        else:
            execute("UPDATE security_alerts SET status = %s, severity = %s, admin_notes = %s WHERE id = %s",
                    (status, severity, notes, alert_id))
            record_admin_action("alert_update", "alert", alert_id,
                                f"status {alert['status']} -> {status}, severity {alert['severity']} -> {severity}")
            flash("Security alert updated.", "success")
            return redirect(url_for("admin.alerts"))
    return render_template("admin/alert_detail.html", alert=alert, severities=SEVERITIES)


@bp.route("/alerts/<int:alert_id>/delete", methods=["POST"])
@admin_required
def alert_delete(alert_id):
    alert = query("SELECT alert_type, description FROM security_alerts WHERE id = %s", (alert_id,), one=True)
    execute("DELETE FROM security_alerts WHERE id = %s", (alert_id,))
    if alert:
        record_admin_action("alert_delete", "alert", alert_id, f"{alert['alert_type']}: {alert['description']}")
    flash("Security alert deleted.", "info")
    return redirect(url_for("admin.alerts"))


# ---------- Orders (read + update status) ----------

ORDER_STATUSES = ("pending", "flagged", "shipped", "cancelled")


@bp.route("/orders")
@admin_required
def orders():
    rows = query("""SELECT o.*, u.username FROM orders o JOIN users u ON u.id = o.user_id
                    ORDER BY FIELD(o.status, 'flagged', 'pending', 'shipped', 'cancelled'), o.created_at DESC""")
    return render_template("admin/orders.html", orders=rows)


@bp.route("/orders/<int:order_id>", methods=["GET", "POST"])
@admin_required
def order_detail(order_id):
    order = query("""SELECT o.*, u.username FROM orders o JOIN users u ON u.id = o.user_id
                     WHERE o.id = %s""", (order_id,), one=True)
    if order is None:
        abort(404)
    if request.method == "POST":
        new_status = request.form.get("status")
        if new_status not in ORDER_STATUSES:
            flash("Please choose a valid order status.", "danger")
        elif order["status"] == "cancelled":
            flash("A cancelled order cannot be changed.", "warning")
        else:
            if new_status == "cancelled":
                from orders import restore_stock
                restore_stock(order_id)
            execute("UPDATE orders SET status = %s WHERE id = %s", (new_status, order_id))
            record_admin_action("order_status", "order", order_id, f"{order['status']} -> {new_status}")
            flash(f"Order #{order_id} is now {new_status}.", "success")
            return redirect(url_for("admin.orders"))
    items = query("SELECT * FROM order_items WHERE order_id = %s", (order_id,))
    alerts = query("SELECT * FROM security_alerts WHERE order_id = %s ORDER BY created_at", (order_id,))
    return render_template("admin/order_detail.html", order=order, items=items, alerts=alerts,
                           statuses=ORDER_STATUSES)


# ---------- Users (read, change role, lock/unlock, delete) ----------

@bp.route("/users")
@admin_required
def users():
    rows = query("SELECT id, username, email, role, is_locked, created_at FROM users ORDER BY id")
    return render_template("admin/users.html", users=rows)


@bp.route("/users/<int:user_id>/update", methods=["POST"])
@admin_required
def user_update(user_id):
    if user_id == g.user["id"]:
        flash("You cannot change your own role or lock yourself out.", "warning")
        return redirect(url_for("admin.users"))
    role = request.form.get("role")
    locked = request.form.get("is_locked") == "1"
    if role not in ("customer", "admin"):
        flash("Please choose a valid role.", "danger")
    else:
        user = query("SELECT username, role, is_locked FROM users WHERE id = %s", (user_id,), one=True)
        if user is None:
            abort(404)
        execute("UPDATE users SET role = %s, is_locked = %s WHERE id = %s", (role, locked, user_id))
        record_admin_action("user_update", "user", user_id,
                            f"{user['username']}: role {user['role']} -> {role}, "
                            f"locked {bool(user['is_locked'])} -> {locked}")
        flash("User updated.", "success")
    return redirect(url_for("admin.users"))


@bp.route("/users/<int:user_id>/delete", methods=["POST"])
@admin_required
def user_delete(user_id):
    if user_id == g.user["id"]:
        flash("You cannot delete your own account here.", "warning")
    else:
        user = query("SELECT username, email FROM users WHERE id = %s", (user_id,), one=True)
        execute("DELETE FROM users WHERE id = %s", (user_id,))
        if user:
            record_admin_action("user_delete", "user", user_id, f"{user['username']} ({user['email']})")
        flash("User deleted.", "info")
    return redirect(url_for("admin.users"))


# ---------- Audit log (read only: nobody can edit or delete entries here) ----------

AUDIT_PAGE_SIZE = 25


@bp.route("/audit")
@admin_required
def audit_log():
    """Who changed what, newest first. Can be filtered by admin and by kind of target."""
    # Everyone who appears in the log, including admins whose account was deleted later
    admins = [row["admin_username"] for row in
              query("SELECT DISTINCT admin_username FROM admin_audit_log ORDER BY admin_username")]
    admin_name = request.args.get("admin", "")
    target = request.args.get("target", "")
    if admin_name not in admins:
        admin_name = ""
    if target not in TARGET_TYPES:
        target = ""

    # The conditions are fixed text; the values always go in through %s placeholders
    where = " WHERE 1 = 1"
    params = ()
    if admin_name:
        where += " AND admin_username = %s"
        params += (admin_name,)
    if target:
        where += " AND target_type = %s"
        params += (target,)

    total = query("SELECT COUNT(*) AS n FROM admin_audit_log" + where, params, one=True)["n"]
    pages = max(1, (total + AUDIT_PAGE_SIZE - 1) // AUDIT_PAGE_SIZE)
    page = request.args.get("page", 1, type=int)
    page = min(max(page, 1), pages)    # keep the page number between 1 and the last page
    entries = query("SELECT * FROM admin_audit_log" + where + " ORDER BY id DESC LIMIT %s OFFSET %s",
                    params + (AUDIT_PAGE_SIZE, (page - 1) * AUDIT_PAGE_SIZE))
    return render_template("admin/audit_log.html", entries=entries, admins=admins, targets=TARGET_TYPES,
                           admin_name=admin_name, target=target, total=total, page=page, pages=pages)
