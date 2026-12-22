"""Parameterized SQL data-access helpers for the goals table.

Every query enforces user_id scoping so users can only access or modify
their own savings goals.
"""

from decimal import Decimal
from app.db import execute, execute_rowcount, fetch_all, fetch_one


def create_goal(
    user_id,
    title,
    target_amount,
    target_date,
    current_amount=Decimal("0.00"),
    icon="bi-piggy-bank",
    color="#2563eb",
):
    """Insert a new savings goal for user_id."""
    query = """
        INSERT INTO goals
            (user_id, title, target_amount, current_amount, target_date, icon, color)
        VALUES (%s, %s, %s, %s, %s, %s, %s)
    """
    return execute(
        query,
        (user_id, title, target_amount, current_amount, target_date, icon, color),
    )


def list_goals(user_id):
    """Return all savings goals owned by user_id, ordered by target_date."""
    query = """
        SELECT id, user_id, title, target_amount, current_amount, target_date,
               icon, color, created_at, updated_at
        FROM goals
        WHERE user_id = %s
        ORDER BY target_date ASC, id ASC
    """
    return fetch_all(query, (user_id,))


def get_goal_by_id(goal_id, user_id):
    """Fetch a single savings goal strictly owned by user_id."""
    query = """
        SELECT id, user_id, title, target_amount, current_amount, target_date,
               icon, color, created_at, updated_at
        FROM goals
        WHERE id = %s AND user_id = %s
    """
    return fetch_one(query, (goal_id, user_id))


def contribute_to_goal(goal_id, user_id, amount):
    """Increment a goal's current_amount strictly scoped to user_id.

    Returns affected row count (0 if goal not found or not owned by user_id).
    """
    clean_amount = Decimal(str(amount)).quantize(Decimal("0.01"))
    if clean_amount <= 0:
        raise ValueError("Contribution amount must be greater than zero.")

    query = """
        UPDATE goals
        SET current_amount = current_amount + %s
        WHERE id = %s AND user_id = %s
    """
    return execute_rowcount(query, (clean_amount, goal_id, user_id))


def delete_goal(goal_id, user_id):
    """Delete a savings goal strictly owned by user_id. Returns affected row count."""
    query = """
        DELETE FROM goals
        WHERE id = %s AND user_id = %s
    """
    return execute_rowcount(query, (goal_id, user_id))
