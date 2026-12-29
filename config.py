"""Application configuration classes loaded from environment variables."""

import os
from datetime import timedelta
from dotenv import load_dotenv

load_dotenv()


def _as_bool(value, default=False):
    if value is None:
        return default
    return str(value).strip().lower() in {"1", "true", "yes", "on"}


# Public placeholder values that must never sign production sessions
INSECURE_SECRET_KEYS = {
    "",
    "dev-only-change-me-in-production",
    "change-this-secret-key-in-dot-env",
    "change-this-to-a-long-random-secret-key",
}


class BaseConfig:
    """Shared base configuration across all environments."""

    SECRET_KEY = os.environ.get("SECRET_KEY", "dev-only-change-me-in-production")
    APP_NAME = "Personal Expense Tracker"
    APP_VERSION = os.environ.get("APP_VERSION", "3.0.0")
    CURRENCY_SYMBOL = os.environ.get("CURRENCY_SYMBOL", "₹")
    MAX_CONTENT_LENGTH = int(os.environ.get("MAX_CONTENT_LENGTH", str(8 * 1024 * 1024)))
    METRICS_TOKEN = os.environ.get("METRICS_TOKEN") or None
    DEMO_LOGIN_ENABLED = _as_bool(os.environ.get("DEMO_LOGIN_ENABLED"), True)

    REQUIRE_SECURE_SECRET_KEY = False

    # Session hardening
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"
    SESSION_COOKIE_SECURE = _as_bool(os.environ.get("SESSION_COOKIE_SECURE"), False)
    PERMANENT_SESSION_LIFETIME = timedelta(hours=12)

    # CSRF protection
    WTF_CSRF_ENABLED = True
    WTF_CSRF_TIME_LIMIT = 3600

    # Database connection settings (MySQL via PyMySQL)
    DB_HOST = os.environ.get("DB_HOST", "127.0.0.1")
    DB_PORT = int(os.environ.get("DB_PORT", "3306"))
    DB_NAME = os.environ.get("DB_NAME", "personal_expense_tracker")
    DB_USER = os.environ.get("DB_USER", "expense_user")
    DB_PASSWORD = os.environ.get("DB_PASSWORD", "")
    DB_SSL = _as_bool(os.environ.get("DB_SSL"), False)
    DB_SSL_CA = os.environ.get("DB_SSL_CA") or None
    DB_CONNECT_RETRIES = int(os.environ.get("DB_CONNECT_RETRIES", "15"))
    DB_CONNECT_RETRY_DELAY = float(os.environ.get("DB_CONNECT_RETRY_DELAY", "2"))

    # Mail configuration (Flask-Mail)
    MAIL_SERVER = os.environ.get("MAIL_SERVER", "localhost")
    MAIL_PORT = int(os.environ.get("MAIL_PORT", "587"))
    MAIL_USE_TLS = _as_bool(os.environ.get("MAIL_USE_TLS"), True)
    MAIL_USE_SSL = _as_bool(os.environ.get("MAIL_USE_SSL"), False)
    MAIL_USERNAME = os.environ.get("MAIL_USERNAME") or None
    MAIL_PASSWORD = os.environ.get("MAIL_PASSWORD") or None
    MAIL_DEFAULT_SENDER = os.environ.get(
        "MAIL_DEFAULT_SENDER", "noreply@expensetracker.local"
    )
    MAIL_SUPPRESS_SEND = _as_bool(os.environ.get("MAIL_SUPPRESS_SEND"), False)

    # Password reset token validity (seconds)
    PASSWORD_RESET_MAX_AGE = int(os.environ.get("PASSWORD_RESET_MAX_AGE", "1800"))

    # Pagination
    EXPENSES_PER_PAGE = 10


class DevelopmentConfig(BaseConfig):
    """Local development configuration."""

    DEBUG = True
    MAIL_SUPPRESS_SEND = _as_bool(os.environ.get("MAIL_SUPPRESS_SEND"), True)


class TestingConfig(BaseConfig):
    """Automated testing configuration."""

    TESTING = True
    DEBUG = False
    WTF_CSRF_ENABLED = True
    MAIL_SUPPRESS_SEND = True
    SESSION_COOKIE_SECURE = False
    DB_HOST = os.environ.get("TEST_DB_HOST", os.environ.get("DB_HOST", "127.0.0.1"))
    DB_PORT = int(os.environ.get("TEST_DB_PORT", os.environ.get("DB_PORT", "3306")))
    DB_NAME = os.environ.get("TEST_DB_NAME", "personal_expense_tracker_test")
    DB_USER = os.environ.get("TEST_DB_USER", os.environ.get("DB_USER", "expense_user"))
    DB_PASSWORD = os.environ.get(
        "TEST_DB_PASSWORD", os.environ.get("DB_PASSWORD", "")
    )
    DB_CONNECT_RETRIES = int(os.environ.get("TEST_DB_CONNECT_RETRIES", "5"))
    DB_CONNECT_RETRY_DELAY = float(os.environ.get("TEST_DB_CONNECT_RETRY_DELAY", "1"))


class ProductionConfig(BaseConfig):
    """Production configuration."""

    DEBUG = False
    TESTING = False
    SESSION_COOKIE_SECURE = _as_bool(os.environ.get("SESSION_COOKIE_SECURE"), True)
    DEMO_LOGIN_ENABLED = _as_bool(os.environ.get("DEMO_LOGIN_ENABLED"), False)
    REQUIRE_SECURE_SECRET_KEY = True


CONFIG_MAP = {
    "development": DevelopmentConfig,
    "testing": TestingConfig,
    "production": ProductionConfig,
}


def get_config(config_name=None):
    """Resolve configuration class by name or FLASK_ENV environment variable."""
    env = (config_name or os.environ.get("FLASK_ENV") or "development").lower()
    return CONFIG_MAP.get(env, DevelopmentConfig)
