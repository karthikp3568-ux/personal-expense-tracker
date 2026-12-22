"""Parameterized SQL data-access helpers for user_settings and account management.

Uses SELECT-then-INSERT/UPDATE for portability between MySQL 8 and SQLite.
"""

from app.constants import VALID_CURRENCIES, VALID_THEMES
from app.db import execute, execute_rowcount, fetch_one


def default_settings(user_id=None):
    """Return default user preference dictionary."""
    return {
        "user_id": user_id,
        "currency_symbol": "₹",
        "theme": "light",
        "notify_budget": 1,
        "notify_recurring": 1,
        "notify_subscriptions": 1,
        "notify_goals": 1,
        "notify_summary": 1,
    }


def get_settings(user_id):
    """Fetch user preferences or return sensible defaults if no row exists."""
    row = fetch_one(
        """
        SELECT id, user_id, currency_symbol, theme, notify_budget,
               notify_recurring, notify_subscriptions, notify_goals,
               notify_summary, updated_at
        FROM user_settings
        WHERE user_id = %s
        """,
        (user_id,),
    )
    if not row:
        return default_settings(user_id)

    return {
        "id": row.get("id"),
        "user_id": row["user_id"],
        "currency_symbol": row.get("currency_symbol") or "₹",
        "theme": row.get("theme") or "light",
        "notify_budget": 1 if int(row.get("notify_budget", 1)) else 0,
        "notify_recurring": 1 if int(row.get("notify_recurring", 1)) else 0,
        "notify_subscriptions": 1 if int(row.get("notify_subscriptions", 1)) else 0,
        "notify_goals": 1 if int(row.get("notify_goals", 1)) else 0,
        "notify_summary": 1 if int(row.get("notify_summary", 1)) else 0,
        "updated_at": row.get("updated_at"),
    }


def upsert_settings(
    user_id,
    currency_symbol,
    theme,
    notify_budget,
    notify_recurring,
    notify_subscriptions,
    notify_goals,
    notify_summary,
):
    """Create or update user preference settings for user_id."""
    clean_currency = (
        currency_symbol if currency_symbol in VALID_CURRENCIES else "₹"
    )
    clean_theme = theme if theme in VALID_THEMES else "light"
    nb = 1 if notify_budget else 0
    nr = 1 if notify_recurring else 0
    ns = 1 if notify_subscriptions else 0
    ng = 1 if notify_goals else 0
    nsum = 1 if notify_summary else 0

    existing = fetch_one(
        """
        SELECT id
        FROM user_settings
        WHERE user_id = %s
        """,
        (user_id,),
    )
    if existing:
        execute_rowcount(
            """
            UPDATE user_settings
            SET currency_symbol = %s,
                theme = %s,
                notify_budget = %s,
                notify_recurring = %s,
                notify_subscriptions = %s,
                notify_goals = %s,
                notify_summary = %s
            WHERE user_id = %s
            """,
            (clean_currency, clean_theme, nb, nr, ns, ng, nsum, user_id),
        )
        return existing["id"]

    return execute(
        """
        INSERT INTO user_settings
            (user_id, currency_symbol, theme, notify_budget, notify_recurring,
             notify_subscriptions, notify_goals, notify_summary)
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
        """,
        (user_id, clean_currency, clean_theme, nb, nr, ns, ng, nsum),
    )


def update_user_profile(user_id, first_name, last_name, email):
    """Update a user's first name, last name, and email address.

    Raises ValueError if the email is already owned by another account.
    """
    clean_first = str(first_name).strip()[:50]
    clean_last = str(last_name).strip()[:50]
    clean_email = str(email).strip().lower()[:120]

    duplicate = fetch_one(
        """
        SELECT id
        FROM users
        WHERE LOWER(email) = LOWER(%s) AND id != %s
        """,
        (clean_email, user_id),
    )
    if duplicate:
        raise ValueError("That email address is already registered to another account.")

    return execute_rowcount(
        """
        UPDATE users
        SET first_name = %s,
            last_name = %s,
            email = %s
        WHERE id = %s
        """,
        (clean_first, clean_last, clean_email, user_id),
    )


def delete_user_account(user_id):
    """Delete a user account; foreign keys cascade related records cleanly."""
    return execute_rowcount(
        """
        DELETE FROM users
        WHERE id = %s
        """,
        (user_id,),
    )
