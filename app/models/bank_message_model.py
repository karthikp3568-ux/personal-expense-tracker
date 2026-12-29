"""Data access for bank-message payments, learned choices, and phone links.

All queries are parameterized and scoped by user_id. Portable across MySQL 8 and SQLite.
"""

from app.db import execute, execute_rowcount, fetch_all, fetch_one, get_db

_COLUMNS = (
    "id, direction, amount, payee, payee_key, entry_date, status, reason, "
    "suggestion, transaction_id, created_at"
)


def rollback():
    get_db().rollback()


def create_payment(user_id, payment, commit=True):
    """Insert one payment. Raises IntegrityError if it was already received."""
    query = """
        INSERT INTO bank_payments
            (user_id, ref_hash, direction, amount, payee, payee_key, entry_date,
             status, reason, suggestion)
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
    """
    fields = (
        "ref_hash", "direction", "amount", "payee", "payee_key", "entry_date",
        "status", "reason", "suggestion",
    )
    return execute(query, (user_id, *(payment[f] for f in fields)), commit=commit)


def payment_exists(user_id, ref_hash):
    row = fetch_one(
        "SELECT id FROM bank_payments WHERE user_id = %s AND ref_hash = %s", (user_id, ref_hash)
    )
    return row is not None


def set_transaction(payment_id, user_id, transaction_id):
    return execute_rowcount(
        "UPDATE bank_payments SET transaction_id = %s WHERE id = %s AND user_id = %s",
        (transaction_id, payment_id, user_id),
    )


def claim_pending(payment_id, user_id, status):
    """Mark a waiting payment as handled, without committing. 0 means already handled."""
    return execute_rowcount(
        "UPDATE bank_payments SET status = %s "
        "WHERE id = %s AND user_id = %s AND status = 'pending'",
        (status, payment_id, user_id),
        commit=False,
    )


def get_payment(payment_id, user_id):
    return fetch_one(
        f"SELECT {_COLUMNS} FROM bank_payments WHERE id = %s AND user_id = %s",
        (payment_id, user_id),
    )


def list_pending(user_id):
    return fetch_all(
        f"SELECT {_COLUMNS} FROM bank_payments WHERE user_id = %s AND status = 'pending' "
        "ORDER BY entry_date DESC, id DESC LIMIT 50",
        (user_id,),
    )


def list_recent(user_id, limit=15):
    return fetch_all(
        f"SELECT {_COLUMNS} FROM bank_payments WHERE user_id = %s AND status <> 'pending' "
        "ORDER BY id DESC LIMIT %s",
        (user_id, limit),
    )


def find_manual_expense(user_id, amount, entry_date):
    """Return an expense with this amount and day that did not come from a bank message."""
    query = """
        SELECT t.id
        FROM transactions t
        LEFT JOIN bank_payments b ON b.transaction_id = t.id
        WHERE t.user_id = %s AND t.amount = %s AND t.transaction_date = %s AND b.id IS NULL
        LIMIT 1
    """
    return fetch_one(query, (user_id, amount, entry_date))


def get_payee_key_for_transaction(transaction_id, user_id):
    row = fetch_one(
        "SELECT payee_key FROM bank_payments WHERE transaction_id = %s AND user_id = %s",
        (transaction_id, user_id),
    )
    return row["payee_key"] if row else None


def get_rule(user_id, payee_key):
    row = fetch_one(
        "SELECT choice FROM payee_rules WHERE user_id = %s AND payee_key = %s",
        (user_id, payee_key),
    )
    return row["choice"] if row else None


def save_rule(user_id, payee_key, choice):
    """Remember what the user chose for a payee."""
    current = get_rule(user_id, payee_key)
    if current == choice:
        return
    if current is None:
        execute(
            "INSERT INTO payee_rules (user_id, payee_key, choice) VALUES (%s, %s, %s)",
            (user_id, payee_key, choice),
        )
    else:
        execute_rowcount(
            "UPDATE payee_rules SET choice = %s WHERE user_id = %s AND payee_key = %s",
            (choice, user_id, payee_key),
        )


def delete_rule(user_id, payee_key):
    return execute_rowcount(
        "DELETE FROM payee_rules WHERE user_id = %s AND payee_key = %s", (user_id, payee_key)
    )


def replace_link(user_id, token_hash):
    """Give the user a new phone link; the old one stops working."""
    execute_rowcount("DELETE FROM message_links WHERE user_id = %s", (user_id,), commit=False)
    return execute(
        "INSERT INTO message_links (user_id, token_hash) VALUES (%s, %s)", (user_id, token_hash)
    )


def delete_link(user_id):
    return execute_rowcount("DELETE FROM message_links WHERE user_id = %s", (user_id,))


def has_link(user_id):
    return fetch_one("SELECT id FROM message_links WHERE user_id = %s", (user_id,)) is not None


def get_link_owner(token_hash):
    row = fetch_one("SELECT user_id FROM message_links WHERE token_hash = %s", (token_hash,))
    return row["user_id"] if row else None
