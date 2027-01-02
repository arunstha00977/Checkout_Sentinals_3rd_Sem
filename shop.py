"""Public shop pages: product list and product details."""
from flask import Blueprint, abort, current_app, jsonify, render_template, request, url_for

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


def categories_with_photo():
    """Categories that have products, each with the picture of its newest product (for the homepage)."""
    rows = query("SELECT id, name, description FROM categories ORDER BY id")
    products = query("""SELECT category_id, image_filename FROM products
                        WHERE category_id IS NOT NULL ORDER BY image_filename IS NULL, id DESC""")
    for c in rows:
        own = [p for p in products if p["category_id"] == c["id"]]
        c["count"] = len(own)
        c["image_filename"] = own[0]["image_filename"] if own else None
    return [c for c in rows if c["count"]]


# Sorting happens in Python because the price a customer pays depends on the running sale
SORTS = {
    "name": ("Name", lambda p: p["name"].lower()),
    "price": ("Price, low to high", lambda p: p["price"]),
    "price-desc": ("Price, high to low", lambda p: -p["price"]),
    "newest": ("Newest", lambda p: -p["id"]),
}


def find_products(search="", category_id=None):
    sql, params = "SELECT * FROM products WHERE 1 = 1", []
    if search:
        sql += " AND (name LIKE %s OR description LIKE %s)"
        params += [f"%{search}%"] * 2
    if category_id:
        sql += " AND category_id = %s"
        params.append(category_id)
    return apply_sale(query(sql + " ORDER BY name", tuple(params)))


@bp.route("/")
def products():
    search = request.args.get("q", "").strip()[:100]
    category = None
    if request.args.get("category"):
        category = query("SELECT * FROM categories WHERE id = %s",
                         (request.args.get("category", type=int),), one=True)
        if category is None:
            abort(404)
    on_sale = request.args.get("sale") == "1" and current_sale() is not None
    sort = request.args.get("sort")
    if sort not in SORTS:
        sort = "name"

    rows = find_products(search, category["id"] if category else None)
    if on_sale:
        rows = [p for p in rows if p["old_price"]]
    rows.sort(key=SORTS[sort][1])
    categories = query("SELECT id, name FROM categories ORDER BY id")
    return render_template("products/list.html", products=rows, search=search, on_sale=on_sale, sort=sort,
                           sorts=SORTS, category=category, categories=categories)


@bp.route("/search.json")
def search_json():
    """Suggestions for the search box (used by main.js)."""
    search = request.args.get("q", "").strip()[:100]
    if len(search) < 2:
        return jsonify([])
    image_url = current_app.jinja_env.globals["product_image_url"]
    npr = current_app.jinja_env.filters["npr"]
    return jsonify([{"name": p["name"], "price": npr(p["price"]), "image": image_url(p),
                     "url": url_for("shop.product_detail", product_id=p["id"])}
                    for p in find_products(search)[:5]])


@bp.route("/<int:product_id>")
def product_detail(product_id):
    product = query("""SELECT p.*, c.name AS category_name FROM products p
                       LEFT JOIN categories c ON c.id = p.category_id WHERE p.id = %s""", (product_id,), one=True)
    if product is None:
        abort(404)
    apply_sale([product])
    # products from the same category first, then others
    related = apply_sale(query("""SELECT * FROM products WHERE id != %s AND stock > 0
                                  ORDER BY (category_id <=> %s) DESC, id DESC LIMIT 4""",
                               (product_id, product["category_id"])))
    return render_template("products/detail.html", product=product, related=related)
