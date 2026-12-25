"""Checkout Sentinels - a secure online shop with a built-in security monitor."""
import os

from flask import Flask, g, render_template, url_for
from flask_wtf.csrf import CSRFError, CSRFProtect

import db
from config import Config
from sale import countdown_parts, current_sale
from security import load_logged_in_user

csrf = CSRFProtect()


def create_app(config_class=Config):
    """Build the Flask app. Tests pass TestConfig so they use a separate database."""
    app = Flask(__name__)
    app.config.from_object(config_class)

    csrf.init_app(app)   # every POST form must carry a valid CSRF token
    db.init_app(app)
    app.before_request(load_logged_in_user)

    import account
    import auth
    import shop
    import admin
    import orders
    import pages
    app.register_blueprint(auth.bp)
    app.register_blueprint(account.bp)
    app.register_blueprint(shop.bp)
    app.register_blueprint(admin.bp)
    app.register_blueprint(orders.bp)
    app.register_blueprint(pages.bp)

    @app.after_request
    def set_security_headers(response):
        # Basic hardening headers sent with every page
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"            # stops clickjacking
        response.headers["Referrer-Policy"] = "same-origin"
        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; img-src 'self' data:; style-src 'self'; script-src 'self'"
        )
        return response

    @app.template_global()
    def product_image_url(product):
        """URL of a product's image, or the placeholder when it has none."""
        name = product.get("image_filename")
        if name and name.startswith("sample/"):      # pictures that ship with the project
            return url_for("static", filename="img/products/" + name)
        if name:
            return url_for("static", filename="uploads/products/" + name)
        return url_for("static", filename="img/placeholder.svg")

    @app.template_global()
    def asset(filename):
        """URL of a CSS/JS file with ?v=<last change>, so browsers fetch the new file after an update."""
        path = os.path.join(app.static_folder, filename)
        return url_for("static", filename=filename, v=int(os.path.getmtime(path)))

    app.add_template_filter(lambda amount: f"NPR {amount:,.2f}".removesuffix(".00"), "npr")
    app.add_template_global(current_sale)
    app.add_template_global(countdown_parts)

    @app.route("/")
    def index():
        deals = shop.sale_products(limit=5)
        return render_template("index.html", deals=deals, featured=deals or shop.featured_products(limit=5),
                               categories=shop.categories_with_photo())

    register_error_handlers(app)

    return app


def register_error_handlers(app):
    """Friendly error pages. Details of server errors are never shown to the visitor."""
    def page(code, title, message):
        return render_template("errors/error.html", code=code, title=title, message=message), code

    @app.errorhandler(CSRFError)
    def csrf_error(e):
        return page(400, "Form expired", "Your form was missing a security token or it expired. "
                                         "Go back, refresh the page and try again.")

    @app.errorhandler(403)
    def forbidden(e):
        return page(403, "Access denied", "You do not have permission to view this page. "
                                          "If you think this is a mistake, please contact the shop admin.")

    @app.errorhandler(404)
    def not_found(e):
        return page(404, "Page not found", "We could not find that page. It may have been moved or deleted.")

    @app.errorhandler(405)
    def method_not_allowed(e):
        return page(405, "Not allowed", "That action is not available on this page.")

    @app.errorhandler(413)
    def too_large(e):
        return page(413, "File too large", "That upload is too big. Images must be 2 MB or smaller.")

    @app.errorhandler(500)
    def server_error(e):
        app.logger.exception("Server error")
        g.sale = None     # the database may be the problem, so don't ask it again for the error page
        return page(500, "Something went wrong", "Please try again in a moment.")


app = create_app()

if __name__ == "__main__":
    app.run(debug=False)
