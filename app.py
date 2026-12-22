"""Checkout Sentinels - a secure online shop with a built-in security monitor."""
from flask import Flask, render_template, url_for
from flask_wtf.csrf import CSRFError, CSRFProtect

import db
from config import Config
from security import load_logged_in_user

csrf = CSRFProtect()


def create_app():
    app = Flask(__name__)
    app.config.from_object(Config)

    csrf.init_app(app)   # every POST form must carry a valid CSRF token
    db.init_app(app)
    app.before_request(load_logged_in_user)

    import auth
    import shop
    import admin
    import orders
    app.register_blueprint(auth.bp)
    app.register_blueprint(shop.bp)
    app.register_blueprint(admin.bp)
    app.register_blueprint(orders.bp)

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
        if product.get("image_filename"):
            return url_for("static", filename="uploads/products/" + product["image_filename"])
        return url_for("static", filename="img/placeholder.svg")

    @app.route("/")
    def index():
        return render_template("index.html", featured=shop.featured_products())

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
        return page(500, "Something went wrong", "Please try again in a moment.")


app = create_app()

if __name__ == "__main__":
    app.run(debug=False)
