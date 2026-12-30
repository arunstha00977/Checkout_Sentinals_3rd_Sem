"""Tests for the rotating security log file."""
import logging
import os

import pytest
from werkzeug.security import generate_password_hash

from app import create_app
from config import TestConfig
from db import execute
from conftest import reset_test_database
from security_log import log_event, logger


@pytest.fixture
def log_app(tmp_path):
    """An app whose security log goes to a fresh file in a temporary folder."""
    class LogConfig(TestConfig):
        SECURITY_LOG_FILE = str(tmp_path / "logs" / "security.log")
        SECURITY_LOG_MAX_BYTES = 2000
        SECURITY_LOG_BACKUPS = 2

    reset_test_database()
    app = create_app(LogConfig)
    yield app
    for handler in list(logger.handlers):
        handler.flush()


def read_log(app):
    for handler in logger.handlers:
        handler.flush()
    with open(app.config["SECURITY_LOG_FILE"], encoding="utf-8") as f:
        return f.read()


def make_user(app, username="alice"):
    with app.app_context():
        execute("INSERT INTO users (username, email, password_hash) VALUES (%s, %s, %s)",
                (username, f"{username}@example.com", generate_password_hash("Str0ng#Pass")))


def test_log_folder_and_file_are_created(log_app):
    assert read_log(log_app) == ""


def test_failed_and_successful_logins_are_logged(log_app):
    make_user(log_app)
    client = log_app.test_client()
    client.post("/auth/login", data={"username": "alice", "password": "Wrong#Pass1"})
    client.post("/auth/login", data={"username": "alice", "password": "Str0ng#Pass"})
    text = read_log(log_app)
    assert "event=LOGIN_FAILED ip=127.0.0.1 username=alice" in text
    assert "event=LOGIN_OK ip=127.0.0.1 username=alice" in text


def test_passwords_are_never_logged(log_app):
    make_user(log_app)
    client = log_app.test_client()
    client.post("/auth/login", data={"username": "alice", "password": "Wrong#Pass1"})
    client.post("/auth/login", data={"username": "alice", "password": "Str0ng#Pass"})
    text = read_log(log_app)
    assert "Wrong#Pass1" not in text
    assert "Str0ng#Pass" not in text


def test_brute_force_alert_is_logged_as_warning(log_app):
    make_user(log_app)
    client = log_app.test_client()
    for _ in range(log_app.config["MAX_FAILED_LOGINS"]):
        client.post("/auth/login", data={"username": "alice", "password": "Wrong#Pass1"})
    lines = [line for line in read_log(log_app).splitlines() if "event=ALERT" in line]
    assert len(lines) == 1
    assert " WARNING " in lines[0]
    assert "type=brute_force severity=high" in lines[0]


def test_registration_is_logged(log_app):
    log_app.test_client().post("/auth/register", data={
        "username": "bob", "email": "bob@example.com",
        "password": "Str0ng#Pass", "confirm": "Str0ng#Pass",
    })
    assert "event=REGISTER ip=127.0.0.1" in read_log(log_app)


def test_line_breaks_cannot_forge_log_lines(log_app):
    # An attacker types a username with a line break to add a fake "LOGIN_OK" line
    client = log_app.test_client()
    client.post("/auth/login", data={"username": "x\nevent=LOGIN_OK username=admin", "password": "a"})
    lines = read_log(log_app).splitlines()
    assert len(lines) == 1
    assert "event=LOGIN_FAILED" in lines[0]
    assert "\\n" in lines[0]


def test_log_rotates_when_it_gets_big(log_app):
    with log_app.test_request_context("/"):
        for i in range(100):
            log_event("TEST", level=logging.INFO, number=i)
    path = log_app.config["SECURITY_LOG_FILE"]
    assert os.path.exists(path + ".1")
    assert os.path.exists(path + ".2")
    assert not os.path.exists(path + ".3")          # only SECURITY_LOG_BACKUPS old files are kept
    assert os.path.getsize(path) <= log_app.config["SECURITY_LOG_MAX_BYTES"]
