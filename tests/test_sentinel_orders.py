"""Tests for the Sentinel order rules: large orders and order bursts.

Orders go through the real checkout page, so the tests check the whole path:
cart -> checkout -> Sentinel -> order status and security alert.
"""
import pytest
from werkzeug.security import generate_password_hash

from db import execute, query

CHECKOUT_FORM = {
    "full_name": "Alice Shrestha",
    "phone": "9812345678",
    "address": "Ward 4, Lalitpur, Nepal",
    "payment_method": "cod",
}


@pytest.fixture
def customer(app, client):
    """A logged-in customer. Returns the user's id."""
    with app.app_context():
        user_id = execute(
            "INSERT INTO users (username, email, password_hash) VALUES (%s, %s, %s)",
            ("alice", "alice@example.com", generate_password_hash("Str0ng#Pass")),
        )
    client.post("/auth/login", data={"username": "alice", "password": "Str0ng#Pass"})
    return user_id


def cheapest_product(app):
    with app.app_context():
        return query("SELECT id FROM products ORDER BY price LIMIT 1", one=True)["id"]


def place_order(client, product_id, quantity=1):
    client.post(f"/cart/add/{product_id}", data={"quantity": quantity})
    return client.post("/checkout", data=CHECKOUT_FORM, follow_redirects=True)


def last_order(app):
    with app.app_context():
        return query("SELECT * FROM orders ORDER BY id DESC LIMIT 1", one=True)


def alerts_of_type(app, alert_type):
    with app.app_context():
        return query("SELECT * FROM security_alerts WHERE alert_type = %s ORDER BY id", (alert_type,))


# ---------- Normal orders ----------

def test_small_order_is_not_flagged(app, client, customer):
    response = place_order(client, cheapest_product(app))
    assert b"Thank you!" in response.data
    assert last_order(app)["status"] == "pending"
    with app.app_context():
        assert query("SELECT COUNT(*) AS n FROM security_alerts", one=True)["n"] == 0


# ---------- Large order rule ----------

def test_large_order_is_flagged_with_medium_alert(app, client, customer):
    app.config["LARGE_ORDER_AMOUNT"] = 100        # make a normal basket count as "large"
    response = place_order(client, cheapest_product(app), quantity=2)

    order = last_order(app)
    assert order["status"] == "flagged"
    assert b"quick security check" in response.data

    alerts = alerts_of_type(app, "large_order")
    assert len(alerts) == 1
    assert alerts[0]["severity"] == "medium"
    assert alerts[0]["order_id"] == order["id"]
    assert alerts[0]["user_id"] == customer


def test_order_exactly_at_the_limit_is_not_flagged(app, client, customer):
    product_id = cheapest_product(app)
    place_order(client, product_id)
    total = last_order(app)["total"]

    # The rule is "above the limit", so a total equal to the limit is fine
    app.config["LARGE_ORDER_AMOUNT"] = total
    place_order(client, product_id)
    assert last_order(app)["status"] == "pending"
    assert alerts_of_type(app, "large_order") == []


def test_flagged_order_shows_customer_message(app, client, customer):
    app.config["LARGE_ORDER_AMOUNT"] = 100
    place_order(client, cheapest_product(app), quantity=2)
    order = last_order(app)
    page = client.get(f"/orders/{order['id']}")
    assert page.status_code == 200
    assert b"security check" in page.data


# ---------- Order burst rule ----------

def test_orders_up_to_the_limit_are_not_flagged(app, client, customer):
    product_id = cheapest_product(app)
    for _ in range(app.config["MAX_ORDERS_PER_WINDOW"]):
        place_order(client, product_id)
    with app.app_context():
        statuses = [r["status"] for r in query("SELECT status FROM orders")]
    assert statuses == ["pending"] * app.config["MAX_ORDERS_PER_WINDOW"]
    assert alerts_of_type(app, "order_burst") == []


def test_one_order_too_many_is_flagged_with_high_alert(app, client, customer):
    product_id = cheapest_product(app)
    for _ in range(app.config["MAX_ORDERS_PER_WINDOW"] + 1):
        place_order(client, product_id)

    order = last_order(app)
    assert order["status"] == "flagged"
    alerts = alerts_of_type(app, "order_burst")
    assert len(alerts) == 1
    assert alerts[0]["severity"] == "high"
    assert alerts[0]["order_id"] == order["id"]


def test_old_orders_do_not_count_towards_a_burst(app, client, customer):
    product_id = cheapest_product(app)
    for _ in range(app.config["MAX_ORDERS_PER_WINDOW"]):
        place_order(client, product_id)
    with app.app_context():
        execute("UPDATE orders SET created_at = NOW() - INTERVAL %s MINUTE",
                (app.config["ORDER_WINDOW_MINUTES"] + 1,))

    place_order(client, product_id)
    assert last_order(app)["status"] == "pending"
    assert alerts_of_type(app, "order_burst") == []


def test_other_customers_orders_do_not_count(app, client, customer):
    product_id = cheapest_product(app)
    with app.app_context():
        other_id = execute(
            "INSERT INTO users (username, email, password_hash) VALUES ('bob', 'bob@example.com', 'x')"
        )
        for _ in range(app.config["MAX_ORDERS_PER_WINDOW"] + 2):
            execute(
                """INSERT INTO orders (user_id, full_name, phone, shipping_address, payment_method, total)
                   VALUES (%s, 'Bob Rai', '9812345678', 'Ward 1, Kathmandu', 'cod', 100)""",
                (other_id,),
            )

    place_order(client, product_id)
    assert last_order(app)["status"] == "pending"
    assert alerts_of_type(app, "order_burst") == []


def test_large_burst_order_raises_both_alerts(app, client, customer):
    product_id = cheapest_product(app)
    for _ in range(app.config["MAX_ORDERS_PER_WINDOW"]):
        place_order(client, product_id)
    app.config["LARGE_ORDER_AMOUNT"] = 100
    place_order(client, product_id, quantity=2)

    assert last_order(app)["status"] == "flagged"
    assert len(alerts_of_type(app, "large_order")) == 1
    assert len(alerts_of_type(app, "order_burst")) == 1
