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
