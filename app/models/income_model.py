"""Parameterized SQL data-access and aggregation helpers for the income table.

Every query enforces user_id scoping so users can only access or modify
their own income records.
"""

from app.db import execute, execute_rowcount, fetch_all, fetch_one


def create_income(user_id, amount, source, description, income_date):
    """Insert a new income record for the given user."""
    query = """
        INSERT INTO income (user_id, amount, source, description, income_date)
        VALUES (%s, %s, %s, %s, %s)
    """
    return execute(query, (user_id, amount, source, description, income_date))


def _build_filter_clause(user_id, month=None, year=None, source=None):
    """Build parameterized WHERE conditions and bind values for income queries."""
    clauses = ["user_id = %s"]
    params = [user_id]

    if year:
        clauses.append("YEAR(income_date) = %s")
        params.append(int(year))
    if month:
        clauses.append("MONTH(income_date) = %s")
        params.append(int(month))
    if source:
        clauses.append("source = %s")
        params.append(source)

    return " AND ".join(clauses), params


def list_income(user_id, month=None, year=None, source=None, limit=50, offset=0):
    """Return paginated income entries matching filters, scoped to user_id."""
    where_sql, params = _build_filter_clause(
        user_id, month=month, year=year, source=source
    )
    query = f"""
        SELECT id, user_id, amount, source, description, income_date, created_at
        FROM income
        WHERE {where_sql}
        ORDER BY income_date DESC, id DESC
        LIMIT %s OFFSET %s
    """
    params.extend([int(limit), int(offset)])
    return fetch_all(query, tuple(params))


def get_income_by_id(income_id, user_id):
    """Fetch a single income record strictly owned by user_id."""
    query = """
        SELECT id, user_id, amount, source, description, income_date, created_at
        FROM income
        WHERE id = %s AND user_id = %s
    """
    return fetch_one(query, (income_id, user_id))


def delete_income(income_id, user_id):
    """Delete an income record strictly owned by user_id. Returns affected row count."""
    query = """
        DELETE FROM income
        WHERE id = %s AND user_id = %s
    """
    return execute_rowcount(query, (income_id, user_id))


def get_period_income_total(user_id, year, month=None):
    """Return total income and count for a year (and optional month)."""
    if month is not None:
        query = """
            SELECT COALESCE(SUM(amount), 0) AS total, COUNT(*) AS entry_count
            FROM income
            WHERE user_id = %s
              AND YEAR(income_date) = %s
              AND MONTH(income_date) = %s
        """
        return fetch_one(query, (user_id, int(year), int(month)))

    query = """
        SELECT COALESCE(SUM(amount), 0) AS total, COUNT(*) AS entry_count
        FROM income
        WHERE user_id = %s
          AND YEAR(income_date) = %s
    """
    return fetch_one(query, (user_id, int(year)))


def get_monthly_income_totals(user_id, year):
    """Return income totals grouped by month (1-12) for a given year."""
    query = """
        SELECT MONTH(income_date) AS inc_month,
               COALESCE(SUM(amount), 0) AS total,
               COUNT(*) AS entry_count
        FROM income
        WHERE user_id = %s AND YEAR(income_date) = %s
        GROUP BY MONTH(income_date)
        ORDER BY inc_month ASC
    """
    return fetch_all(query, (user_id, int(year)))


def get_source_totals(user_id, year=None, month=None):
    """Return income totals grouped by source, highest first."""
    where_sql, params = _build_filter_clause(user_id, month=month, year=year)
    query = f"""
        SELECT source,
               COALESCE(SUM(amount), 0) AS total,
               COUNT(*) AS entry_count
        FROM income
        WHERE {where_sql}
        GROUP BY source
        ORDER BY total DESC, source ASC
    """
    return fetch_all(query, tuple(params))


def get_lifetime_income(user_id):
    """Return lifetime income count, total amount, and date bounds."""
    query = """
        SELECT COUNT(*) AS entry_count,
               COALESCE(SUM(amount), 0) AS total_income,
               MIN(income_date) AS first_income_date,
               MAX(income_date) AS last_income_date
        FROM income
        WHERE user_id = %s
    """
    return fetch_one(query, (user_id,))
