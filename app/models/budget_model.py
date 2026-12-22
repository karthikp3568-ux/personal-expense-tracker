"""Parameterized SQL data-access functions for the budgets table.

Every query enforces user_id scoping so users can only access or modify
their own budget limits. Uses SELECT-then-INSERT/UPDATE for portability
between MySQL 8 and SQLite test/preview mode.
"""

from app.db import execute, execute_rowcount, fetch_all, fetch_one


def upsert_budget(user_id, category, monthly_limit, alert_threshold=80):
    """Create or update a monthly budget cap for (user_id, category)."""
    existing = fetch_one(
        """
        SELECT id
        FROM budgets
        WHERE user_id = %s AND category = %s
        """,
        (user_id, category),
    )
    if existing:
        execute_rowcount(
            """
            UPDATE budgets
            SET monthly_limit = %s,
                alert_threshold = %s
            WHERE id = %s AND user_id = %s
            """,
            (monthly_limit, int(alert_threshold), existing["id"], user_id),
        )
        return existing["id"]

    return execute(
        """
        INSERT INTO budgets (user_id, category, monthly_limit, alert_threshold)
        VALUES (%s, %s, %s, %s)
        """,
        (user_id, category, monthly_limit, int(alert_threshold)),
    )


def list_budgets(user_id):
    """Return all budgets owned by user_id, with overall ('ALL') budget first."""
    query = """
        SELECT id, user_id, category, monthly_limit, alert_threshold,
               created_at, updated_at
        FROM budgets
        WHERE user_id = %s
        ORDER BY CASE WHEN category = 'ALL' THEN 0 ELSE 1 END, category ASC
    """
    return fetch_all(query, (user_id,))


def get_budget_by_id(budget_id, user_id):
    """Fetch a single budget strictly owned by user_id."""
    query = """
        SELECT id, user_id, category, monthly_limit, alert_threshold,
               created_at, updated_at
        FROM budgets
        WHERE id = %s AND user_id = %s
    """
    return fetch_one(query, (budget_id, user_id))


def delete_budget(budget_id, user_id):
    """Delete a budget strictly owned by user_id. Returns affected row count."""
    query = """
        DELETE FROM budgets
        WHERE id = %s AND user_id = %s
    """
    return execute_rowcount(query, (budget_id, user_id))
