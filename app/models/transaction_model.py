"""Parameterized SQL data-access functions for the transactions table.

Every query enforces user_id scoping so users can only access or modify
their own financial records.
"""

from app.constants import ALLOWED_SORT_OPTIONS
from app.db import execute, execute_rowcount, fetch_all, fetch_one


def create_transaction(
    user_id, amount, category, description, transaction_date, commit=True
):
    """Insert a new expense record for the given user."""
    query = """
        INSERT INTO transactions
            (user_id, amount, category, description, transaction_date)
        VALUES (%s, %s, %s, %s, %s)
    """
    params = (user_id, amount, category, description, transaction_date)
    return execute(query, params, commit=commit)


def get_transaction_by_id(transaction_id, user_id):
    """Fetch a single expense strictly owned by user_id."""
    query = """
        SELECT id, user_id, amount, category, description, transaction_date,
               created_at, updated_at
        FROM transactions
        WHERE id = %s AND user_id = %s
    """
    return fetch_one(query, (transaction_id, user_id))


def update_transaction(
    transaction_id, user_id, amount, category, description, transaction_date
):
    """Update an expense strictly owned by user_id. Returns affected row count."""
    query = """
        UPDATE transactions
        SET amount = %s,
            category = %s,
            description = %s,
            transaction_date = %s
        WHERE id = %s AND user_id = %s
    """
    return execute_rowcount(
        query,
        (amount, category, description, transaction_date, transaction_id, user_id),
    )


def delete_transaction(transaction_id, user_id):
    """Delete an expense strictly owned by user_id. Returns affected row count."""
    query = """
        DELETE FROM transactions
        WHERE id = %s AND user_id = %s
    """
    return execute_rowcount(query, (transaction_id, user_id))


def _build_filter_clause(user_id, month=None, year=None, category=None, search=None):
    """Build parameterized WHERE conditions and bind values."""
    clauses = ["user_id = %s"]
    params = [user_id]

    if year:
        clauses.append("YEAR(transaction_date) = %s")
        params.append(int(year))
    if month:
        clauses.append("MONTH(transaction_date) = %s")
        params.append(int(month))
    if category:
        clauses.append("category = %s")
        params.append(category)
    if search:
        clauses.append("description LIKE %s")
        params.append(f"%{search.strip()}%")

    return " AND ".join(clauses), params


def list_transactions(
    user_id,
    month=None,
    year=None,
    category=None,
    search=None,
    sort_by="date_desc",
    limit=10,
    offset=0,
):
    """Return paginated transactions matching filters, scoped to user_id."""
    where_sql, params = _build_filter_clause(user_id, month, year, category, search)
    order_sql = ALLOWED_SORT_OPTIONS.get(sort_by, ALLOWED_SORT_OPTIONS["date_desc"])
    query = f"""
        SELECT id, user_id, amount, category, description, transaction_date,
               created_at, updated_at
        FROM transactions
        WHERE {where_sql}
        ORDER BY {order_sql}
        LIMIT %s OFFSET %s
    """
    params.extend([int(limit), int(offset)])
    return fetch_all(query, tuple(params))


def summarize_filtered_transactions(
    user_id, month=None, year=None, category=None, search=None
):
    """Return total amount and row count for the active filter set."""
    where_sql, params = _build_filter_clause(user_id, month, year, category, search)
    query = f"""
        SELECT COUNT(*) AS tx_count,
               COALESCE(SUM(amount), 0) AS total_amount
        FROM transactions
        WHERE {where_sql}
    """
    return fetch_one(query, tuple(params))


def get_recent_transactions(user_id, limit=5):
    """Return the most recent expenses for the dashboard."""
    query = """
        SELECT id, amount, category, description, transaction_date, created_at
        FROM transactions
        WHERE user_id = %s
        ORDER BY transaction_date DESC, id DESC
        LIMIT %s
    """
    return fetch_all(query, (user_id, int(limit)))


def get_available_years(user_id):
    """Return distinct years in which the user recorded expenses (descending)."""
    query = """
        SELECT DISTINCT YEAR(transaction_date) AS tx_year
        FROM transactions
        WHERE user_id = %s
        ORDER BY tx_year DESC
    """
    rows = fetch_all(query, (user_id,))
    return [int(row["tx_year"]) for row in rows]


def get_period_total(user_id, year, month=None):
    """Return total spend and count for a year (and optional month)."""
    if month is not None:
        query = """
            SELECT COALESCE(SUM(amount), 0) AS total, COUNT(*) AS tx_count
            FROM transactions
            WHERE user_id = %s
              AND YEAR(transaction_date) = %s
              AND MONTH(transaction_date) = %s
        """
        return fetch_one(query, (user_id, int(year), int(month)))

    query = """
        SELECT COALESCE(SUM(amount), 0) AS total, COUNT(*) AS tx_count
        FROM transactions
        WHERE user_id = %s
          AND YEAR(transaction_date) = %s
    """
    return fetch_one(query, (user_id, int(year)))


def get_user_lifetime_stats(user_id):
    """Return lifetime expense count, total spent, and earliest transaction date."""
    query = """
        SELECT COUNT(*) AS tx_count,
               COALESCE(SUM(amount), 0) AS total_spent,
               MIN(transaction_date) AS first_tx_date,
               MAX(transaction_date) AS last_tx_date
        FROM transactions
        WHERE user_id = %s
    """
    return fetch_one(query, (user_id,))


def get_category_totals(user_id, year=None, month=None):
    """Return expense totals grouped by category, highest first."""
    where_sql, params = _build_filter_clause(user_id, month=month, year=year)
    query = f"""
        SELECT category,
               COALESCE(SUM(amount), 0) AS total,
               COUNT(*) AS tx_count
        FROM transactions
        WHERE {where_sql}
        GROUP BY category
        ORDER BY total DESC, category ASC
    """
    return fetch_all(query, tuple(params))


def get_monthly_totals(user_id, year):
    """Return expense totals grouped by month (1-12) for a given year."""
    query = """
        SELECT MONTH(transaction_date) AS tx_month,
               COALESCE(SUM(amount), 0) AS total,
               COUNT(*) AS tx_count
        FROM transactions
        WHERE user_id = %s AND YEAR(transaction_date) = %s
        GROUP BY MONTH(transaction_date)
        ORDER BY tx_month ASC
    """
    return fetch_all(query, (user_id, int(year)))


def get_daily_totals(user_id, year, month):
    """Return expense totals grouped by day of month for a given year/month."""
    query = """
        SELECT DAY(transaction_date) AS tx_day,
               COALESCE(SUM(amount), 0) AS total,
               COUNT(*) AS tx_count
        FROM transactions
        WHERE user_id = %s
          AND YEAR(transaction_date) = %s
          AND MONTH(transaction_date) = %s
        GROUP BY DAY(transaction_date)
        ORDER BY tx_day ASC
    """
    return fetch_all(query, (user_id, int(year), int(month)))
