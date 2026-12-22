"""Public shop pages: product list and product details."""
from flask import Blueprint, abort, render_template, request

from db import query
from sale import apply_sale, current_sale

bp = Blueprint("shop", __name__, url_prefix="/shop")


def featured_products(limit=3):
    """Products for the homepage: best sellers first, then the newest. Sold-out products are skipped."""
    rows = query("""SELECT p.id, p.name, p.description, p.price, p.sale_price, p.stock, p.image_filename,
                           COALESCE(SUM(sold.quantity), 0) AS units_sold
                    FROM products p
                    LEFT JOIN (SELECT oi.product_id, oi.quantity
                               FROM order_items oi JOIN orders o ON o.id = oi.order_id
                               WHERE o.status != 'cancelled') AS sold ON sold.product_id = p.id
                    WHERE p.stock > 0
                    GROUP BY p.id, p.name, p.description, p.price, p.sale_price, p.stock, p.image_filename
                    ORDER BY units_sold DESC, p.id DESC
                    LIMIT %s""", (limit,))
    return apply_sale(rows)


def sale_products(limit=None):
    """Discounted products that are in stock, biggest discount first. Empty when no sale is running."""
    if current_sale() is None:
        return []
    rows = query("SELECT * FROM products WHERE sale_price < price AND stock > 0 ORDER BY name")
    return sorted(apply_sale(rows), key=lambda p: -p["percent_off"])[:limit]


@bp.route("/")
def products():
    search = request.args.get("q", "").strip()[:100]
    on_sale = request.args.get("sale") == "1" and current_sale() is not None
    if on_sale:
        rows = sale_products()
        if search:
            rows = [p for p in rows if search.lower() in p["name"].lower()]
    elif search:
        rows = apply_sale(query("SELECT * FROM products WHERE name LIKE %s ORDER BY name",
                                (f"%{search}%",)))
    else:
        rows = apply_sale(query("SELECT * FROM products ORDER BY name"))
    return render_template("products/list.html", products=rows, search=search, on_sale=on_sale)


@bp.route("/<int:product_id>")
def product_detail(product_id):
    product = query("SELECT * FROM products WHERE id = %s", (product_id,), one=True)
    if product is None:
        abort(404)
    apply_sale([product])
    return render_template("products/detail.html", product=product)
