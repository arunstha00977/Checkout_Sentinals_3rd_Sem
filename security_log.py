"""Security event log: one line per event in logs/security.log.

The database already keeps alerts and login attempts, but a plain log file is what
server admins read first (and it still works if the database is down).
RotatingFileHandler starts a new file when the log gets too big and keeps a few old ones,
so the log can never fill the disk.
"""
import logging
import os
from logging.handlers import RotatingFileHandler

from flask import has_request_context, request

logger = logging.getLogger("checkout_sentinels.security")


def setup_security_log(app):
    """Attach a rotating log file to the security logger (called once from create_app)."""
    path = app.config["SECURITY_LOG_FILE"]
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)

    # Remove a handler from an earlier app (tests build a new app for every test)
    for old in list(logger.handlers):
        logger.removeHandler(old)
        old.close()

    handler = RotatingFileHandler(
        path,
        maxBytes=app.config["SECURITY_LOG_MAX_BYTES"],
        backupCount=app.config["SECURITY_LOG_BACKUPS"],
        encoding="utf-8",
    )
    handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s"))
    logger.addHandler(handler)
    logger.setLevel(logging.INFO)
    logger.propagate = False      # keep security events out of the normal console output


def clean(value):
    """Stop log forging: a username like 'bob\\nADMIN LOGIN OK' must not create a fake line."""
    text = str(value)
    return text.replace("\r", "\\r").replace("\n", "\\n")[:200]


def log_event(event, level=logging.INFO, **details):
    """Write one event, e.g. log_event("LOGIN_FAILED", username="bob")."""
    ip = request.remote_addr if has_request_context() else "-"
    parts = [f"event={event}", f"ip={clean(ip)}"]
    parts += [f"{key}={clean(value)}" for key, value in details.items()]
    logger.log(level, " ".join(parts))
