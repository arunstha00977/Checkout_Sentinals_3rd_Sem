"""App configuration. Secrets come from environment variables (.env), never from code."""
import os
import tempfile
from datetime import timedelta

from dotenv import load_dotenv

load_dotenv()


class Config:
    SECRET_KEY = os.environ.get("SECRET_KEY") or os.urandom(32).hex()

    # MySQL connection
    DB_HOST = os.environ.get("DB_HOST", "localhost")
    DB_PORT = int(os.environ.get("DB_PORT", 3306))
    DB_USER = os.environ.get("DB_USER", "root")
    DB_PASSWORD = os.environ.get("DB_PASSWORD", "")
    DB_NAME = os.environ.get("DB_NAME", "checkout_sentinels")

    # Session cookie hardening
    SESSION_COOKIE_HTTPONLY = True        # JavaScript cannot read the session cookie
    SESSION_COOKIE_SAMESITE = "Lax"       # helps against CSRF
    SESSION_COOKIE_SECURE = os.environ.get("SESSION_COOKIE_SECURE", "0") == "1"  # set 1 when using HTTPS
    PERMANENT_SESSION_LIFETIME = timedelta(minutes=30)   # counted from the last page the user opened
    SESSION_WARNING_SECONDS = 120         # the browser shows a warning this long before the session ends

    # Product image uploads
    MAX_IMAGE_BYTES = 2 * 1024 * 1024     # 2 MB per image
    MAX_CONTENT_LENGTH = 3 * 1024 * 1024  # Flask rejects any request body bigger than this (error 413)

    # CSRF tokens (Flask-WTF)
    WTF_CSRF_TIME_LIMIT = 3600

    # security.txt (where people should report security problems)
    SECURITY_CONTACT = os.environ.get("SECURITY_CONTACT", "mailto:security@checkout-sentinels.example")
    SECURITY_TXT_EXPIRES = "2027-12-31T23:59:59.000Z"

    # Security event log file (rotates at 1 MB, keeps 5 old files)
    SECURITY_LOG_FILE = os.environ.get("SECURITY_LOG_FILE", os.path.join(os.path.dirname(__file__), "logs", "security.log"))
    SECURITY_LOG_MAX_BYTES = 1024 * 1024
    SECURITY_LOG_BACKUPS = 5

    # Password reset links
    SITE_URL = os.environ.get("SITE_URL", "http://127.0.0.1:5000")   # start of the link
    RESET_LINK_MINUTES = 30               # a link stops working after this
    MAX_RESET_LINKS_PER_HOUR = 3          # per account

    # Sentinel rules
    MAX_FAILED_LOGINS = 5                 # failed logins before the account is blocked
    LOGIN_WINDOW_MINUTES = 15             # ...within this many minutes
    MAX_FAILED_USERNAMES_PER_IP = 5       # different usernames failing from one IP (same window) before it is blocked
    MAX_REGISTRATIONS_PER_IP = 5          # new accounts allowed from one IP address
    REGISTRATION_WINDOW_MINUTES = 60      # ...within this many minutes
    LARGE_ORDER_AMOUNT = 50000            # NPR; orders above this are flagged
    MAX_ORDERS_PER_WINDOW = 3             # more orders than this...
    ORDER_WINDOW_MINUTES = 10             # ...within this many minutes are flagged


class TestConfig(Config):
    """Settings used by pytest. Tests run against their own database so real data is never touched."""
    TESTING = True
    SECRET_KEY = "test-secret-key"
    DB_NAME = os.environ.get("TEST_DB_NAME", "checkout_sentinels_test")
    WTF_CSRF_ENABLED = False              # tests post forms directly; one test switches it back on
    SECURITY_LOG_FILE = os.path.join(tempfile.gettempdir(), "checkout_sentinels_test", "security.log")
