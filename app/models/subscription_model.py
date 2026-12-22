"""Parameterized SQL data-access helpers for the subscriptions table.

Every query enforces user_id scoping so users can only access or modify
their own subscriptions. Portable across MySQL 8 and SQLite preview/test mode.
"""

from datetime import date, timedelta
from decimal import Decimal
from app.db import execute, execute_rowcount, fetch_all, fetch_one


def _coerce_date(value):
    """Convert a date or ISO YYYY-MM-DD string into a datetime.date instance."""
    if isinstance(value, date):
        return value
    return date.fromisoformat(str(value)[:10])


def create_subscription(
    user_id, name, category, price, billing_cycle, renewal_date, notes=""
):
    """Insert a new active subscription for user_id and return its ID."""
    clean_name = str(name).strip()[:100]
    clean_notes = (str(notes).strip()[:255] or None) if notes is not None else None
    clean_price = Decimal(str(price)).quantize(Decimal("0.01"))
    query = """
        INSERT INTO subscriptions
            (user_id, name, category, price, billing_cycle, renewal_date, status, notes)
        VALUES (%s, %s, %s, %s, %s, %s, 'active', %s)
    """
    return execute(
        query,
        (
            user_id,
            clean_name,
            category,
            clean_price,
            billing_cycle,
            _coerce_date(renewal_date),
            clean_notes,
        ),
    )


def list_subscriptions(user_id, status=None):
    """List subscriptions owned by user_id, optionally filtered by status."""
    if status:
        query = """
            SELECT id, user_id, name, category, price, billing_cycle,
                   renewal_date, status, notes, created_at, updated_at
            FROM subscriptions
            WHERE user_id = %s AND status = %s
            ORDER BY renewal_date ASC, id ASC
        """
        return fetch_all(query, (user_id, status))

    query = """
        SELECT id, user_id, name, category, price, billing_cycle,
               renewal_date, status, notes, created_at, updated_at
        FROM subscriptions
        WHERE user_id = %s
        ORDER BY CASE WHEN status = 'active' THEN 0 ELSE 1 END,
                 renewal_date ASC, id ASC
    """
    return fetch_all(query, (user_id,))


def get_subscription_by_id(sub_id, user_id):
    """Fetch a single subscription strictly owned by user_id."""
    query = """
        SELECT id, user_id, name, category, price, billing_cycle,
               renewal_date, status, notes, created_at, updated_at
        FROM subscriptions
        WHERE id = %s AND user_id = %s
    """
    return fetch_one(query, (sub_id, user_id))


def toggle_status(sub_id, user_id):
    """Flip subscription status between 'active' and 'cancelled'.

    Returns the new status string, or None if not found.
    """
    row = get_subscription_by_id(sub_id, user_id)
    if not row:
        return None

    new_status = "cancelled" if row.get("status") == "active" else "active"
    execute_rowcount(
        """
        UPDATE subscriptions
        SET status = %s
        WHERE id = %s AND user_id = %s
        """,
        (new_status, sub_id, user_id),
    )
    return new_status


def delete_subscription(sub_id, user_id):
    """Delete a subscription strictly owned by user_id. Returns affected row count."""
    query = """
        DELETE FROM subscriptions
        WHERE id = %s AND user_id = %s
    """
    return execute_rowcount(query, (sub_id, user_id))


def _cycle_monthly_and_yearly(price, billing_cycle):
    """Convert a subscription price to its monthly and yearly equivalents."""
    amount = float(price or 0)
    if billing_cycle == "weekly":
        return amount * (52.0 / 12.0), amount * 52.0
    if billing_cycle == "monthly":
        return amount, amount * 12.0
    if billing_cycle == "quarterly":
        return amount / 3.0, amount * 4.0
    if billing_cycle == "yearly":
        return amount / 12.0, amount
    return 0.0, 0.0


def compute_subscription_totals(subs, reference_date=None):
    """Aggregate monthly cost, yearly cost, active count, and upcoming renewals."""
    today = _coerce_date(reference_date) if reference_date is not None else date.today()
    cutoff = today + timedelta(days=7)

    monthly_cost = 0.0
    yearly_cost = 0.0
    active_count = 0
    upcoming_count = 0

    for sub in subs or []:
        if sub.get("status") != "active":
            continue
        active_count += 1
        m_cost, y_cost = _cycle_monthly_and_yearly(
            sub.get("price"), sub.get("billing_cycle")
        )
        monthly_cost += m_cost
        yearly_cost += y_cost

        raw_renewal = sub.get("renewal_date")
        if raw_renewal is not None:
            renewal = _coerce_date(raw_renewal)
            if today <= renewal <= cutoff:
                upcoming_count += 1

    return {
        "monthly_cost": round(monthly_cost, 2),
        "yearly_cost": round(yearly_cost, 2),
        "active_count": active_count,
        "upcoming_count": upcoming_count,
    }
