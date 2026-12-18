"""Public shop pages: product list and product details."""
from flask import Blueprint, abort, render_template, request

from db import query

bp = Blueprint("shop", __name__, url_prefix="/shop")


@bp.route("/")
def products():
    search = request.args.get("q", "").strip()[:100]
    if search:
        rows = query("SELECT * FROM products WHERE name LIKE %s ORDER BY name",
                     (f"%{search}%",))
    else:
        rows = query("SELECT * FROM products ORDER BY name")
    return render_template("products/list.html", products=rows, search=search)


@bp.route("/<int:product_id>")
def product_detail(product_id):
    product = query("SELECT * FROM products WHERE id = %s", (product_id,), one=True)
    if product is None:
        abort(404)
    return render_template("products/detail.html", product=product)
