"""Sale events: which sale is running now, and what each product costs because of it.

A product's sale_price only counts while a sale is running. When the sale ends, every
page and the checkout go back to the normal price without anybody changing the products.
"""
from flask import g

from db import query


def current_sale():
    """The sale running right now, or None. Looked up once per request."""
    if "sale" not in g:
        g.sale = query("""SELECT id, title, tagline, ends_at,
                                 TIMESTAMPDIFF(SECOND, NOW(), ends_at) AS seconds_left
                          FROM sales
                          WHERE starts_at <= NOW() AND ends_at > NOW()
                          ORDER BY ends_at LIMIT 1""", one=True)
    return g.sale


def percent_off(price, sale_price):
    # rounded down, so we never promise a bigger discount than the real one
    return int((price - sale_price) * 100 / price)


def apply_sale(products):
    """Set 'price' to what the customer pays now. 'old_price' is only set on discounted products."""
    running = current_sale() is not None
    for p in products:
        p["old_price"], p["percent_off"] = None, 0
        sale_price = p.get("sale_price")
        if running and sale_price is not None and sale_price < p["price"]:
            p["percent_off"] = percent_off(p["price"], sale_price)
            p["old_price"], p["price"] = p["price"], sale_price
    return products


def countdown_parts(seconds):
    """Split seconds into (label, value) pairs for the countdown."""
    seconds = max(0, int(seconds))
    return [("days", seconds // 86400), ("hours", seconds // 3600 % 24),
            ("minutes", seconds // 60 % 60), ("seconds", seconds % 60)]
