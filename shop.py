"""Public shop pages: product list and product details."""
from flask import Blueprint, abort, render_template, request

from db import query

bp = Blueprint("shop", __name__, url_prefix="/shop")


def featured_products(limit=3):
    """Products for the homepage: best sellers first, then the newest. Sold-out products are skipped."""
    return query("""SELECT p.id, p.name, p.price, p.image_filename,
                           COALESCE(SUM(sold.quantity), 0) AS units_sold
                    FROM products p
                    LEFT JOIN (SELECT oi.product_id, oi.quantity
                               FROM order_items oi JOIN orders o ON o.id = oi.order_id
                               WHERE o.status != 'cancelled') AS sold ON sold.product_id = p.id
                    WHERE p.stock > 0
                    GROUP BY p.id, p.name, p.price, p.image_filename
                    ORDER BY units_sold DESC, p.id DESC
                    LIMIT %s""", (limit,))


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
