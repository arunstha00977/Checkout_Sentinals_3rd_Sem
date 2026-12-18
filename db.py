"""Database helpers. One MySQL connection per request, stored on flask.g.

All queries use placeholders (%s) so user input is never pasted into SQL.
This is what protects the app against SQL injection.
"""
import click
import mysql.connector
from flask import current_app, g


def get_db():
    if "db" not in g:
        cfg = current_app.config
        g.db = mysql.connector.connect(
            host=cfg["DB_HOST"],
            port=cfg["DB_PORT"],
            user=cfg["DB_USER"],
            password=cfg["DB_PASSWORD"],
            database=cfg["DB_NAME"],
            autocommit=True,   # each query is saved straight away; checkout uses an explicit transaction
        )
    return g.db


def close_db(exception=None):
    db = g.pop("db", None)
    if db is not None:
        db.close()


def query(sql, params=(), one=False):
    """Run a SELECT and return rows as dictionaries."""
    cursor = get_db().cursor(dictionary=True)
    cursor.execute(sql, params)
    rows = cursor.fetchall()
    cursor.close()
    return (rows[0] if rows else None) if one else rows


def execute(sql, params=(), commit=True):
    """Run INSERT / UPDATE / DELETE. Returns the new row id (for INSERT)."""
    db = get_db()
    cursor = db.cursor()
    cursor.execute(sql, params)
    if commit:
        db.commit()
    last_id = cursor.lastrowid
    cursor.close()
    return last_id


@click.command("create-admin")
@click.argument("username")
@click.argument("email")
@click.password_option()
def create_admin_command(username, email, password):
    """Create an admin user:  flask --app app create-admin USERNAME EMAIL"""
    from werkzeug.security import generate_password_hash
    from validators import validate_registration

    errors = validate_registration(username, email, password, password)
    if errors:
        for e in errors:
            click.echo(f"Error: {e}")
        return
    if query("SELECT id FROM users WHERE username = %s OR email = %s", (username, email), one=True):
        click.echo("Error: that username or email already exists.")
        return
    execute(
        "INSERT INTO users (username, email, password_hash, role) VALUES (%s, %s, %s, 'admin')",
        (username, email.lower(), generate_password_hash(password)),
    )
    click.echo(f"Admin '{username}' created.")


def init_app(app):
    app.teardown_appcontext(close_db)
    app.cli.add_command(create_admin_command)
