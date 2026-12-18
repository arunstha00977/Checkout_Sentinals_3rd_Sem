"""Checkout Sentinels - a secure online shop with a built-in security monitor."""
from flask import Flask, render_template
from flask_wtf.csrf import CSRFProtect

import db
from config import Config

csrf = CSRFProtect()


def create_app():
    app = Flask(__name__)
    app.config.from_object(Config)

    csrf.init_app(app)   # every POST form must carry a valid CSRF token
    db.init_app(app)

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

    @app.route("/")
    def index():
        return render_template("index.html")

    return app


app = create_app()

if __name__ == "__main__":
    app.run(debug=False)
