"""Shared pytest fixtures.

Every test gets a fresh copy of the test database, built from schema.sql, so tests never
depend on each other and never touch the real checkout_sentinels database.
"""
import os
import sys

import mysql.connector
import pytest

# Let the tests import app.py, config.py and the other modules from the project folder
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app import create_app          # noqa: E402
from config import Config, TestConfig  # noqa: E402

SCHEMA_FILE = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "schema.sql")


def schema_statements(db_name):
    """Read schema.sql, point it at the test database and split it into single statements."""
    with open(SCHEMA_FILE, encoding="utf-8") as f:
        lines = [line for line in f if not line.strip().startswith("--")]
    sql = "".join(lines).replace("checkout_sentinels", db_name)
    return [part.strip() for part in sql.split(";") if part.strip()]


def reset_test_database():
    """Drop the test database and build it again from schema.sql (tables and sample data)."""
    db_name = TestConfig.DB_NAME
    if db_name == Config.DB_NAME:
        raise RuntimeError("TEST_DB_NAME must be different from DB_NAME, or the tests would wipe your real data.")

    conn = mysql.connector.connect(
        host=TestConfig.DB_HOST,
        port=TestConfig.DB_PORT,
        user=TestConfig.DB_USER,
        password=TestConfig.DB_PASSWORD,
    )
    cursor = conn.cursor()
    cursor.execute(f"DROP DATABASE IF EXISTS `{db_name}`")
    for statement in schema_statements(db_name):
        cursor.execute(statement)
    conn.commit()
    cursor.close()
    conn.close()


@pytest.fixture
def app():
    """A Flask app that uses TestConfig and a freshly built test database."""
    reset_test_database()
    test_app = create_app(TestConfig)
    yield test_app


@pytest.fixture
def client(app):
    """Flask test client: sends fake browser requests to the app without starting a server."""
    return app.test_client()
