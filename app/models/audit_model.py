"""Parameterized SQL helpers for the audit_logs activity feed.

Audit logging is best-effort and must never interrupt user workflows.
"""

import logging
from app.db import execute, fetch_all

logger = logging.getLogger(__name__)


def log_event(user_id, action, details):
    """Record an audit log event safely; never raises on failure."""
    try:
        clean_action = str(action or "event").strip()[:60]
        clean_details = str(details or "").strip()[:255]
        return execute(
            """
            INSERT INTO audit_logs (user_id, action, details)
            VALUES (%s, %s, %s)
            """,
            (user_id, clean_action, clean_details),
        )
    except Exception as exc:
        logger.warning("Failed to record audit log event (%s): %s", action, exc)
        return None


def list_recent_events(user_id, limit=25):
    """Return recent audit events strictly owned by user_id, newest first."""
    safe_limit = max(1, min(200, int(limit or 25)))
    query = """
        SELECT id, user_id, action, details, created_at
        FROM audit_logs
        WHERE user_id = %s
        ORDER BY created_at DESC, id DESC
        LIMIT %s
    """
    return fetch_all(query, (user_id, safe_limit))
