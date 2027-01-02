"""Cart, checkout and the customer's own orders."""
from decimal import Decimal

from flask import (Blueprint, abort, flash, g, jsonify, redirect, render_template, request,
                   session, url_for)

import sentinel
from db import execute, get_db, query
from sale import apply_sale
from security import login_required
from shop import featured_products
from validators import parse_quantity, validate_checkout

bp = Blueprint("orders", __name__)


def get_cart():
    """Cart lives in the (signed) session as {product_id: quantity}."""
    return session.setdefault("cart", {})


def cart_items():
    """Load cart products from the database. Prices always come from the DB, never the browser."""
    cart = get_cart()
    if not cart:
        return [], Decimal("0")
    ids = [int(pid) for pid in cart]
    placeholders = ", ".join(["%s"] * len(ids))
    products = apply_sale(query(f"SELECT * FROM products WHERE id IN ({placeholders})", tuple(ids)))
    # Drop products that were deleted since they were added to the cart
    found = {str(p["id"]) for p in products}
    for pid in list(cart):
        if pid not in found:
            cart.pop(pid)
            session.modified = True
    items, total = [], Decimal("0")
    for p in products:
        qty = cart[str(p["id"])]
        subtotal = p["price"] * qty
        total += subtotal
        items.append({"product": p, "quantity": qty, "subtotal": subtotal})
    return items, total


# ---------- Cart ----------
# Anyone can fill a cart. Logging in is only needed at checkout.

@bp.route("/cart")
def cart():
    items, total = cart_items()
    suggestions = [] if items else featured_products(limit=4)
    return render_template("cart/cart.html", items=items, total=total, suggestions=suggestions)


@bp.route("/cart/add/<int:product_id>", methods=["POST"])
def cart_add(product_id):
    product = query("SELECT id, name, stock FROM products WHERE id = %s", (product_id,), one=True)
    if product is None:
        abort(404)
    cart = get_cart()
    in_cart = cart.get(str(product_id), 0)
    qty = parse_quantity(request.form.get("quantity", 1))
    added = False
    if qty is None or in_cart + qty > 99:
        message, category = "You can order between 1 and 99 of each product.", "danger"
    elif in_cart + qty > product["stock"]:
        message, category = f"Sorry, only {product['stock']} of {product['name']} in stock.", "warning"
    else:
        cart[str(product_id)] = in_cart + qty
        session.modified = True
        added = True
        message, category = f"Added {product['name']} to your cart.", "success"

    # main.js asks for JSON so the page does not reload. Without JavaScript the form still works.
    if request.accept_mimetypes.best == "application/json":
        return jsonify(added=added, message=message, cart_count=sum(cart.values()))
    flash(message, category)
    return redirect(url_for("orders.cart"))


@bp.route("/cart/update/<int:product_id>", methods=["POST"])
def cart_update(product_id):
    cart = get_cart()
    qty = parse_quantity(request.form.get("quantity"))
    product = query("SELECT stock FROM products WHERE id = %s", (product_id,), one=True)
    if str(product_id) not in cart or product is None:
        abort(404)
    if qty is None or qty > product["stock"]:
        flash("Enter a quantity between 1 and the amount in stock.", "danger")
    else:
        cart[str(product_id)] = qty
        session.modified = True
        flash("Cart updated.", "success")
    return redirect(url_for("orders.cart"))


@bp.route("/cart/remove/<int:product_id>", methods=["POST"])
def cart_remove(product_id):
    get_cart().pop(str(product_id), None)
    session.modified = True
    flash("Item removed from your cart.", "info")
    return redirect(url_for("orders.cart"))


# ---------- Checkout ----------

@bp.route("/checkout", methods=["GET", "POST"])
@login_required
def checkout():
    items, total = cart_items()
    if not items:
        flash("Your cart is empty. Add a product before checking out.", "warning")
        return redirect(url_for("shop.products"))

    form = {"full_name": "", "phone": "", "address": "", "payment_method": "cod"}
    if request.method == "POST":
        form = {k: request.form.get(k, "").strip() for k in form}
        errors = validate_checkout(form["full_name"], form["phone"], form["address"], form["payment_method"])
        if errors:
            for e in errors:
                flash(e, "danger")
            return render_template("cart/checkout.html", items=items, total=total, form=form)

        # A sale can end while the form is open. The form's total is never used as the price,
        # only compared, so nobody is charged a total they have not seen.
        shown_total = request.form.get("shown_total")
        if shown_total is not None and shown_total != str(total):
            flash("Prices have changed since you opened this page. Please check the new total.", "warning")
            return render_template("cart/checkout.html", items=items, total=total, form=form)

        order_id = place_order(items, form)
        if order_id is None:
            return redirect(url_for("orders.cart"))

        session.pop("cart", None)
        order_total = sum(i["subtotal"] for i in items)
        if sentinel.check_order(g.user["id"], order_id, order_total):
            execute("UPDATE orders SET status = 'flagged' WHERE id = %s", (order_id,))
            flash(f"Order #{order_id} placed. We are doing a quick security check "
                  "before it ships.", "warning")
        else:
            flash(f"Order #{order_id} placed. Thank you!", "success")
        return redirect(url_for("orders.order_detail", order_id=order_id, placed=1))

    return render_template("cart/checkout.html", items=items, total=total, form=form)


def place_order(items, form):
    """Create the order in one transaction, locking product rows so stock can't go negative."""
    db = get_db()
    cursor = db.cursor(dictionary=True)
    try:
        db.start_transaction()
        total = Decimal("0")
        for item in items:
            cursor.execute("SELECT id, name, price, sale_price, stock FROM products WHERE id = %s FOR UPDATE",
                           (item["product"]["id"],))
            p = cursor.fetchone()
            if p is None or p["stock"] < item["quantity"]:
                db.rollback()
                flash(f"Not enough stock for {item['product']['name']}. Please update your cart.", "danger")
                return None
            apply_sale([p])
            item["product"] = p
            item["subtotal"] = p["price"] * item["quantity"]
            total += item["subtotal"]

        cursor.execute(
            """INSERT INTO orders (user_id, full_name, phone, shipping_address, payment_method, total)
               VALUES (%s, %s, %s, %s, %s, %s)""",
            (g.user["id"], form["full_name"], form["phone"], form["address"], form["payment_method"], total),
        )
        order_id = cursor.lastrowid
        for item in items:
            p = item["product"]
            cursor.execute(
                """INSERT INTO order_items (order_id, product_id, product_name, quantity, unit_price)
                   VALUES (%s, %s, %s, %s, %s)""",
                (order_id, p["id"], p["name"], item["quantity"], p["price"]),
            )
            cursor.execute("UPDATE products SET stock = stock - %s WHERE id = %s", (item["quantity"], p["id"]))
        db.commit()
        return order_id
    except Exception:
        db.rollback()
        raise
    finally:
        cursor.close()


# ---------- My orders ----------

@bp.route("/orders")
@login_required
def my_orders():
    rows = query("SELECT * FROM orders WHERE user_id = %s ORDER BY created_at DESC", (g.user["id"],))
    return render_template("cart/orders.html", orders=rows)


def get_own_order(order_id):
    """Load an order only if it belongs to the logged-in user (admins can see all).
    This stops users reading other people's orders by changing the number in the URL (IDOR)."""
    order = query("SELECT * FROM orders WHERE id = %s", (order_id,), one=True)
    if order is None or (order["user_id"] != g.user["id"] and g.user["role"] != "admin"):
        abort(404)
    return order


@bp.route("/orders/<int:order_id>")
@login_required
def order_detail(order_id):
    order = get_own_order(order_id)
    items = query("SELECT * FROM order_items WHERE order_id = %s", (order_id,))
    just_placed = request.args.get("placed") == "1"      # the confirmation page after checkout
    return render_template("cart/order_detail.html", order=order, items=items, just_placed=just_placed)


@bp.route("/orders/<int:order_id>/cancel", methods=["POST"])
@login_required
def order_cancel(order_id):
    order = get_own_order(order_id)
    if order["status"] not in ("pending", "flagged"):
        flash("This order can no longer be cancelled.", "warning")
    else:
        restore_stock(order_id)
        execute("UPDATE orders SET status = 'cancelled' WHERE id = %s", (order_id,))
        flash(f"Order #{order_id} cancelled.", "info")
    return redirect(url_for("orders.order_detail", order_id=order_id))


def restore_stock(order_id):
    for item in query("SELECT product_id, quantity FROM order_items WHERE order_id = %s", (order_id,)):
        if item["product_id"]:
            execute("UPDATE products SET stock = stock + %s WHERE id = %s",
                    (item["quantity"], item["product_id"]))
