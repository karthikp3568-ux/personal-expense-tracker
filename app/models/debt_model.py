"""Lend & Borrow data-access model.

Each row is one money movement between the user and a person. All queries are
parameterized and scoped by user_id. Portable across MySQL 8 and SQLite.
"""

from app.db import execute, execute_rowcount, fetch_all, fetch_one


def create_entry(user_id, person_name, kind, amount, note, entry_date):
    """Insert one lend/borrow movement and return its id."""
    query = """
        INSERT INTO debts (user_id, person_name, kind, amount, note, entry_date)
        VALUES (%s, %s, %s, %s, %s, %s)
    """
    return execute(query, (user_id, person_name, kind, amount, note, entry_date))


def list_entries(user_id):
    """Return every movement owned by the user, oldest first."""
    query = """
        SELECT id, person_name, kind, amount, note, entry_date, created_at
        FROM debts
        WHERE user_id = %s
        ORDER BY entry_date ASC, id ASC
    """
    return fetch_all(query, (user_id,))


def get_entry(entry_id, user_id):
    """Return one movement only if it belongs to the user."""
    query = """
        SELECT id, person_name, kind, amount, note, entry_date
        FROM debts
        WHERE id = %s AND user_id = %s
    """
    return fetch_one(query, (entry_id, user_id))


def delete_entry(entry_id, user_id):
    """Delete one movement owned by the user and return the affected row count."""
    return execute_rowcount(
        "DELETE FROM debts WHERE id = %s AND user_id = %s", (entry_id, user_id)
    )
