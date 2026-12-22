"""Parameterized SQL data-access helpers for the recurring_expenses table.

Every query enforces user_id scoping so users can only access or modify
their own scheduled bills and subscriptions.
"""

import calendar
from datetime import date, timedelta
from app.db import execute, execute_rowcount, fetch_all, fetch_one


def _coerce_date(value):
    """Convert a date or ISO YYYY-MM-DD string into a datetime.date instance."""
    if isinstance(value, date):
        return value
    return date.fromisoformat(str(value)[:10])


def compute_next_due_date(current_due_date, frequency):
    """Advance a due date by one billing cycle, clamping month-end safely."""
    base = _coerce_date(current_due_date)
    if frequency == "daily":
        return base + timedelta(days=1)
    if frequency == "weekly":
        return base + timedelta(days=7)
    if frequency == "monthly":
        year = base.year + (base.month // 12)
        month = (base.month % 12) + 1
        last_day = calendar.monthrange(year, month)[1]
        return date(year, month, min(base.day, last_day))
    if frequency == "yearly":
        year = base.year + 1
        last_day = calendar.monthrange(year, base.month)[1]
        return date(year, base.month, min(base.day, last_day))
    raise ValueError(f"Unsupported recurring frequency: {frequency}")


def create_recurring(user_id, amount, category, description, frequency, next_due_date):
    """Insert a new active recurring expense for user_id."""
    query = """
        INSERT INTO recurring_expenses
            (user_id, amount, category, description, frequency, next_due_date, is_active)
        VALUES (%s, %s, %s, %s, %s, %s, 1)
    """
    return execute(
        query,
        (user_id, amount, category, description, frequency, _coerce_date(next_due_date)),
    )


def list_recurring(user_id, active_only=False):
    """List recurring expenses owned by user_id, soonest due first."""
    if active_only:
        query = """
            SELECT id, user_id, amount, category, description, frequency,
                   next_due_date, is_active, created_at, updated_at
            FROM recurring_expenses
            WHERE user_id = %s AND is_active = 1
            ORDER BY next_due_date ASC, id ASC
        """
    else:
        query = """
            SELECT id, user_id, amount, category, description, frequency,
                   next_due_date, is_active, created_at, updated_at
            FROM recurring_expenses
            WHERE user_id = %s
            ORDER BY is_active DESC, next_due_date ASC, id ASC
        """
    return fetch_all(query, (user_id,))


def get_recurring_by_id(recurring_id, user_id):
    """Fetch a single recurring expense strictly owned by user_id."""
    query = """
        SELECT id, user_id, amount, category, description, frequency,
               next_due_date, is_active, created_at, updated_at
        FROM recurring_expenses
        WHERE id = %s AND user_id = %s
    """
    return fetch_one(query, (recurring_id, user_id))


def get_due_recurring(user_id, up_to_date=None):
    """Return active recurring expenses due on or before up_to_date."""
    cutoff = _coerce_date(up_to_date) if up_to_date is not None else date.today()
    query = """
        SELECT id, user_id, amount, category, description, frequency,
               next_due_date, is_active, created_at, updated_at
        FROM recurring_expenses
        WHERE user_id = %s AND is_active = 1 AND next_due_date <= %s
        ORDER BY next_due_date ASC, id ASC
    """
    return fetch_all(query, (user_id, cutoff))


def advance_due_date(recurring_id, user_id, new_due_date=None):
    """Advance next_due_date to the next cycle (or explicit date). Returns new date or None."""
    row = get_recurring_by_id(recurring_id, user_id)
    if not row:
        return None

    target_date = (
        _coerce_date(new_due_date)
        if new_due_date is not None
        else compute_next_due_date(row["next_due_date"], row["frequency"])
    )
    execute_rowcount(
        """
        UPDATE recurring_expenses
        SET next_due_date = %s
        WHERE id = %s AND user_id = %s
        """,
        (target_date, recurring_id, user_id),
    )
    return target_date


def toggle_recurring(recurring_id, user_id):
    """Toggle is_active between 1 and 0. Returns the new boolean state or None."""
    row = get_recurring_by_id(recurring_id, user_id)
    if not row:
        return None

    new_state = 0 if int(row["is_active"]) else 1
    execute_rowcount(
        """
        UPDATE recurring_expenses
        SET is_active = %s
        WHERE id = %s AND user_id = %s
        """,
        (new_state, recurring_id, user_id),
    )
    return bool(new_state)


def delete_recurring(recurring_id, user_id):
    """Delete a recurring expense strictly owned by user_id. Returns affected row count."""
    query = """
        DELETE FROM recurring_expenses
        WHERE id = %s AND user_id = %s
    """
    return execute_rowcount(query, (recurring_id, user_id))
