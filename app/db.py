"""MySQL database connection management, parameterized helpers, and startup retry."""

import logging
import ssl
import time
from functools import lru_cache
import pymysql
from pymysql.cursors import DictCursor
from flask import current_app, g

logger = logging.getLogger(__name__)


@lru_cache(maxsize=4)
def _ssl_context(cadata=None):
    """Build a verifying TLS context once; loading certificates per request is slow."""
    return ssl.create_default_context(cadata=cadata)


def _connect_kwargs(config):
    kwargs = {
        "host": config["DB_HOST"],
        "port": config["DB_PORT"],
        "user": config["DB_USER"],
        "password": config["DB_PASSWORD"],
        "database": config["DB_NAME"],
        "charset": "utf8mb4",
        "cursorclass": DictCursor,
        "autocommit": False,
        "connect_timeout": 5,
    }
    ca = config.get("DB_SSL_CA")
    if ca and ca.lstrip().startswith("-----BEGIN"):
        # Certificate text pasted into an environment variable (e.g. on Vercel)
        pem = ca.replace("\\n", "\n")
        kwargs["ssl"] = _ssl_context(pem)
    elif ca:
        kwargs["ssl"] = {"ca": ca}
    elif config.get("DB_SSL"):
        kwargs["ssl"] = _ssl_context()
    return kwargs


def get_db():
    """Return a request-scoped PyMySQL connection, opening one if needed."""
    if "db" not in g:
        g.db = pymysql.connect(**_connect_kwargs(current_app.config))
    return g.db


def close_db(error=None):
    """Close the request-scoped MySQL connection during teardown."""
    db = g.pop("db", None)
    if db is not None:
        if error is not None:
            try:
                db.rollback()
            except pymysql.MySQLError:
                pass
        try:
            db.close()
        except pymysql.MySQLError:
            pass


def fetch_one(query, params=()):
    """Execute a parameterized SELECT query and return a single dict row or None."""
    conn = get_db()
    with conn.cursor() as cursor:
        cursor.execute(query, params)
        return cursor.fetchone()


def fetch_all(query, params=()):
    """Execute a parameterized SELECT query and return a list of dict rows."""
    conn = get_db()
    with conn.cursor() as cursor:
        cursor.execute(query, params)
        return cursor.fetchall()


def execute(query, params=(), commit=True):
    """Execute a parameterized INSERT/UPDATE/DELETE query and return lastrowid."""
    conn = get_db()
    try:
        with conn.cursor() as cursor:
            cursor.execute(query, params)
            last_id = cursor.lastrowid
        if commit:
            conn.commit()
        return last_id
    except Exception:
        conn.rollback()
        raise


def execute_rowcount(query, params=(), commit=True):
    """Execute a parameterized UPDATE/DELETE query and return affected row count."""
    conn = get_db()
    try:
        with conn.cursor() as cursor:
            affected = cursor.execute(query, params)
        if commit:
            conn.commit()
        return affected
    except Exception:
        conn.rollback()
        raise


def check_db_connection(app):
    """Verify database connectivity for the /health endpoint."""
    conn = None
    try:
        conn = pymysql.connect(**_connect_kwargs(app.config))
        with conn.cursor() as cursor:
            cursor.execute("SELECT 1")
            cursor.fetchone()
        return True
    except pymysql.MySQLError as exc:
        logger.warning("Database health check failed: %s", exc)
        return False
    finally:
        if conn is not None:
            conn.close()


def wait_for_db(app, max_retries=None, delay=None):
    """Retry connecting to MySQL during application startup until ready."""
    retries = (
        max_retries
        if max_retries is not None
        else app.config.get("DB_CONNECT_RETRIES", 15)
    )
    retry_delay = (
        delay
        if delay is not None
        else app.config.get("DB_CONNECT_RETRY_DELAY", 2)
    )

    for attempt in range(1, retries + 1):
        if check_db_connection(app):
            logger.info("Connected to MySQL on attempt %d/%d.", attempt, retries)
            return True
        if attempt < retries:
            logger.info(
                "MySQL not ready (attempt %d/%d). Retrying in %.1fs...",
                attempt,
                retries,
                retry_delay,
            )
            time.sleep(retry_delay)

    raise RuntimeError(
        f"Could not connect to MySQL database after {retries} attempts."
    )


def init_db_hooks(app):
    """Register request teardown hook for automatic connection cleanup."""
    app.teardown_appcontext(close_db)
