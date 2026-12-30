"""Admin panel. Every route here needs the 'admin' role (role-based access control)."""
from datetime import date, timedelta

from flask import Blueprint, abort, flash, g, redirect, render_template, request, url_for

from audit import record_admin_action
from db import execute, query
from security import admin_required
from uploads import delete_product_image, save_product_image
from validators import validate_category, validate_product, validate_sale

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
        "messages": query("SELECT COUNT(*) AS n FROM contact_messages WHERE status = 'new'", one=True)["n"],
        "low_stock": query("SELECT COUNT(*) AS n FROM products WHERE stock <= 10", one=True)["n"],
        "failed_logins": query("""SELECT COUNT(*) AS n FROM login_attempts
                                  WHERE success = FALSE AND created_at > NOW() - INTERVAL 1 DAY""", one=True)["n"],
    }
    recent_alerts = query("""SELECT * FROM security_alerts WHERE status = 'open'
                             ORDER BY created_at DESC LIMIT 5""")
    recent_orders = query("""SELECT o.id, o.total, o.status, o.created_at, u.username
                             FROM orders o JOIN users u ON u.id = o.user_id
                             ORDER BY o.created_at DESC, o.id DESC LIMIT 5""")
    return render_template("admin/dashboard.html", stats=stats, recent_alerts=recent_alerts,
                           recent_orders=recent_orders, days=orders_per_day())


def orders_per_day(number_of_days=7):
    """Order value for each of the last days, for the dashboard chart. Cancelled orders are left out."""
    rows = query("""SELECT DATE(created_at) AS day, COUNT(*) AS orders, SUM(total) AS total FROM orders
                    WHERE status != 'cancelled' AND created_at >= CURDATE() - INTERVAL %s DAY
                    GROUP BY DATE(created_at)""", (number_of_days - 1,))
    by_day = {r["day"]: r for r in rows}
    days = [date.today() - timedelta(days=n) for n in range(number_of_days - 1, -1, -1)]
    result = [{"day": d, "orders": by_day[d]["orders"] if d in by_day else 0,
               "total": by_day[d]["total"] if d in by_day else 0} for d in days]
    highest = max(r["total"] for r in result) or 1
    for r in result:
        r["percent"] = round(float(r["total"] / highest) * 100)
    return result


# ---------- Products CRUD ----------

@bp.route("/products")
@admin_required
def products():
    rows = query("""SELECT p.*, c.name AS category_name FROM products p
                    LEFT JOIN categories c ON c.id = p.category_id ORDER BY p.id DESC""")
    return render_template("admin/products.html", products=rows)


def all_categories():
    return query("SELECT id, name FROM categories ORDER BY name")


def chosen_category():
    """The category picked in the product form, or None if it is empty or does not exist."""
    category_id = request.form.get("category_id", type=int)
    return category_id if any(c["id"] == category_id for c in all_categories()) else None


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
            new_id = execute("""INSERT INTO products (name, description, price, sale_price, stock,
                                                      image_filename, category_id)
                                VALUES (%s, %s, %s, %s, %s, %s, %s)""",
                             (product["name"], product["description"], product["price"], product["sale_price"],
                              product["stock"], image_filename, chosen_category()))
            record_admin_action("product_create", "product", new_id,
                                f"{product['name']}, price {product['price']}, stock {product['stock']}")
            flash(f"Product '{product['name']}' added.", "success")
            return redirect(url_for("admin.products"))
    return render_template("admin/product_form.html", product=product, editing=False,
                           categories=all_categories())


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
                       stock = %s, image_filename = %s, category_id = %s WHERE id = %s""",
                    (cleaned["name"], cleaned["description"], cleaned["price"], cleaned["sale_price"],
                     cleaned["stock"], image_filename, chosen_category(), product_id))
            record_admin_action("product_update", "product", product_id,
                                f"{cleaned['name']}, price {cleaned['price']}, stock {cleaned['stock']}")
            flash("Product updated.", "success")
            return redirect(url_for("admin.products"))
    return render_template("admin/product_form.html", product=product, editing=True,
                           categories=all_categories())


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


# ---------- Categories CRUD ----------

@bp.route("/categories", methods=["GET", "POST"])
@bp.route("/categories/<int:category_id>/edit", methods=["GET", "POST"])
@admin_required
def categories(category_id=None):
    """The list and the add/edit form share one page."""
    form = {"name": "", "description": ""}
    if category_id is not None:
        form = query("SELECT * FROM categories WHERE id = %s", (category_id,), one=True)
        if form is None:
            abort(404)
    if request.method == "POST":
        errors, cleaned = validate_category(request.form.get("name"), request.form.get("description"))
        if not errors and query("SELECT id FROM categories WHERE name = %s AND id != %s",
                                (cleaned["name"], category_id or 0), one=True):
            errors.append("There is already a category with that name.")
        if errors:
            for e in errors:
                flash(e, "danger")
            form = cleaned
        else:
            if category_id is None:
                new_id = execute("INSERT INTO categories (name, description) VALUES (%s, %s)",
                                 (cleaned["name"], cleaned["description"]))
                record_admin_action("category_create", "category", new_id, cleaned["name"])
            else:
                execute("UPDATE categories SET name = %s, description = %s WHERE id = %s",
                        (cleaned["name"], cleaned["description"], category_id))
                record_admin_action("category_update", "category", category_id, cleaned["name"])
            flash(f"Category '{cleaned['name']}' saved.", "success")
            return redirect(url_for("admin.categories"))
    rows = query("""SELECT c.*, COUNT(p.id) AS products FROM categories c
                    LEFT JOIN products p ON p.category_id = c.id
                    GROUP BY c.id, c.name, c.description ORDER BY c.id""")
    return render_template("admin/categories.html", categories=rows, form=form, editing=category_id is not None)


@bp.route("/categories/<int:category_id>/delete", methods=["POST"])
@admin_required
def category_delete(category_id):
    category = query("SELECT name FROM categories WHERE id = %s", (category_id,), one=True)
    execute("DELETE FROM categories WHERE id = %s", (category_id,))
    if category:
        record_admin_action("category_delete", "category", category_id, category["name"])
    flash("Category deleted. Its products are still in the shop.", "info")
    return redirect(url_for("admin.categories"))


# ---------- Messages from the contact page ----------

@bp.route("/messages")
@admin_required
def messages():
    rows = query("SELECT * FROM contact_messages ORDER BY FIELD(status, 'new', 'done'), created_at DESC, id DESC")
    return render_template("admin/messages.html", messages=rows)


@bp.route("/messages/<int:message_id>/status", methods=["POST"])
@admin_required
def message_status(message_id):
    status = request.form.get("status")
    if status not in ("new", "done"):
        abort(400)
    message = query("SELECT status FROM contact_messages WHERE id = %s", (message_id,), one=True)
    if message is None:
        abort(404)
    execute("UPDATE contact_messages SET status = %s WHERE id = %s", (status, message_id))
    record_admin_action("message_status", "message", message_id, f"{message['status']} -> {status}")
    flash("Message marked as done." if status == "done" else "Message marked as new.", "success")
    return redirect(url_for("admin.messages"))


@bp.route("/messages/<int:message_id>/delete", methods=["POST"])
@admin_required
def message_delete(message_id):
    message = query("SELECT name, email FROM contact_messages WHERE id = %s", (message_id,), one=True)
    execute("DELETE FROM contact_messages WHERE id = %s", (message_id,))
    if message:
        record_admin_action("message_delete", "message", message_id, f"from {message['name']} ({message['email']})")
    flash("Message deleted.", "info")
    return redirect(url_for("admin.messages"))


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
