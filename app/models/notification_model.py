"""Parameterized SQL data-access helpers for the notifications table.

Every query enforces user_id scoping and uses SELECT-before-INSERT for
idempotent deduplication portable across MySQL 8 and SQLite.
"""

import sqlite3
from pymysql.err import IntegrityError as PyMySQLIntegrityError
from app.db import execute, execute_rowcount, fetch_all, fetch_one


def create_notification(
    user_id, notif_type, title, message, severity="info", dedup_key=None
):
    """Insert a notification if (user_id, dedup_key) does not already exist.

    Returns the newly inserted notification ID, or None if skipped as duplicate.
    """
    clean_dedup = str(dedup_key).strip()[:120] if dedup_key is not None else None
    if clean_dedup:
        existing = fetch_one(
            """
            SELECT id
            FROM notifications
            WHERE user_id = %s AND dedup_key = %s
            """,
            (user_id, clean_dedup),
        )
        if existing:
            return None

    clean_type = str(notif_type).strip()[:40]
    clean_title = str(title).strip()[:120]
    clean_message = str(message).strip()[:255]
    clean_severity = str(severity or "info").strip()[:20]

    try:
        return execute(
            """
            INSERT INTO notifications
                (user_id, notif_type, title, message, severity, dedup_key, is_read)
            VALUES (%s, %s, %s, %s, %s, %s, 0)
            """,
            (
                user_id,
                clean_type,
                clean_title,
                clean_message,
                clean_severity,
                clean_dedup,
            ),
        )
    except (PyMySQLIntegrityError, sqlite3.IntegrityError):
        if clean_dedup:
            return None
        raise


def list_notifications(user_id, unread_only=False, limit=50):
    """Return notifications owned by user_id, newest first."""
    safe_limit = max(1, min(200, int(limit or 50)))
    if unread_only:
        query = """
            SELECT id, user_id, notif_type, title, message, severity,
                   dedup_key, is_read, created_at
            FROM notifications
            WHERE user_id = %s AND is_read = 0
            ORDER BY created_at DESC, id DESC
            LIMIT %s
        """
        return fetch_all(query, (user_id, safe_limit))

    query = """
        SELECT id, user_id, notif_type, title, message, severity,
               dedup_key, is_read, created_at
        FROM notifications
        WHERE user_id = %s
        ORDER BY is_read ASC, created_at DESC, id DESC
        LIMIT %s
    """
    return fetch_all(query, (user_id, safe_limit))


def count_unread(user_id):
    """Return the number of unread notifications for user_id."""
    row = fetch_one(
        """
        SELECT COUNT(*) AS unread_count
        FROM notifications
        WHERE user_id = %s AND is_read = 0
        """,
        (user_id,),
    )
    return int(row["unread_count"]) if row and row.get("unread_count") is not None else 0


def mark_read(notif_id, user_id):
    """Mark a single notification as read strictly scoped to user_id."""
    return execute_rowcount(
        """
        UPDATE notifications
        SET is_read = 1
        WHERE id = %s AND user_id = %s
        """,
        (notif_id, user_id),
    )


def mark_read_by_key(user_id, dedup_key):
    """Mark the notification with this dedup_key as read."""
    return execute_rowcount(
        "UPDATE notifications SET is_read = 1 WHERE user_id = %s AND dedup_key = %s",
        (user_id, dedup_key),
    )


def mark_all_read(user_id):
    """Mark all unread notifications for user_id as read."""
    return execute_rowcount(
        """
        UPDATE notifications
        SET is_read = 1
        WHERE user_id = %s AND is_read = 0
        """,
        (user_id,),
    )


def delete_notification(notif_id, user_id):
    """Delete a notification strictly owned by user_id."""
    return execute_rowcount(
        """
        DELETE FROM notifications
        WHERE id = %s AND user_id = %s
        """,
        (notif_id, user_id),
    )
