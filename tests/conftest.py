"""Pytest fixtures for Personal Expense Tracker.

Defaults to real MySQL 8 (matching Docker & GitHub Actions CI).
When running locally without a MySQL server or Docker daemon, set
TEST_DB_BACKEND=sqlite explicitly to exercise full Flask routes, WTForms,
auth, CRUD, SQL aggregations, and security checks against an isolated
file-backed SQLite database strictly inside the test harness.
"""

import os
import re
import sqlite3
from datetime import date, datetime
import pymysql
import pytest
from app import create_app
from app import db as db_module

BACKEND = os.environ.get("TEST_DB_BACKEND", "mysql").strip().lower()

SQLITE_SCHEMA = """
PRAGMA foreign_keys = ON;
CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    first_name TEXT NOT NULL,
    last_name TEXT NOT NULL,
    email TEXT NOT NULL UNIQUE,
    username TEXT NOT NULL UNIQUE,
    password_hash TEXT NOT NULL,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS transactions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL,
    amount NUMERIC(12, 2) NOT NULL CHECK (amount > 0),
    category TEXT NOT NULL CHECK (category IN (
        'Miscellaneous', 'Food', 'Transportation', 'Groceries',
        'Clothing', 'Household', 'Rent', 'Bills and Taxes', 'Vacations'
    )),
    description TEXT NOT NULL,
    transaction_date DATE NOT NULL,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (user_id) REFERENCES users (id) ON DELETE CASCADE
);
CREATE TABLE IF NOT EXISTS budgets (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL,
    category TEXT NOT NULL,
    monthly_limit NUMERIC(12, 2) NOT NULL CHECK (monthly_limit > 0),
    alert_threshold INTEGER NOT NULL DEFAULT 80 CHECK (alert_threshold BETWEEN 10 AND 100),
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(user_id, category),
    FOREIGN KEY (user_id) REFERENCES users (id) ON DELETE CASCADE
);
CREATE TABLE IF NOT EXISTS income (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL,
    amount NUMERIC(12, 2) NOT NULL CHECK (amount > 0),
    source TEXT NOT NULL CHECK (source IN ('Salary', 'Freelance', 'Investment', 'Gift', 'Refund', 'Other')),
    description TEXT NOT NULL,
    income_date DATE NOT NULL,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (user_id) REFERENCES users (id) ON DELETE CASCADE
);
CREATE TABLE IF NOT EXISTS recurring_expenses (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL,
    amount NUMERIC(12, 2) NOT NULL CHECK (amount > 0),
    category TEXT NOT NULL,
    description TEXT NOT NULL,
    frequency TEXT NOT NULL CHECK (frequency IN ('daily', 'weekly', 'monthly', 'yearly')),
    kind TEXT NOT NULL DEFAULT 'expense',
    next_due_date DATE NOT NULL,
    last_processed_date DATE NULL,
    is_active INTEGER NOT NULL DEFAULT 1,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (user_id) REFERENCES users (id) ON DELETE CASCADE
);
CREATE TABLE IF NOT EXISTS goals (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL,
    title TEXT NOT NULL,
    target_amount NUMERIC(12, 2) NOT NULL CHECK (target_amount > 0),
    current_amount NUMERIC(12, 2) NOT NULL DEFAULT 0 CHECK (current_amount >= 0),
    target_date DATE NOT NULL,
    icon TEXT NOT NULL DEFAULT 'bi-piggy-bank',
    color TEXT NOT NULL DEFAULT '#2563eb',
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (user_id) REFERENCES users (id) ON DELETE CASCADE
);
CREATE TABLE IF NOT EXISTS audit_logs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL,
    action TEXT NOT NULL,
    details TEXT NOT NULL,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (user_id) REFERENCES users (id) ON DELETE CASCADE
);
CREATE TABLE IF NOT EXISTS subscriptions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL,
    name TEXT NOT NULL,
    category TEXT NOT NULL DEFAULT 'Bills and Taxes',
    price NUMERIC(12, 2) NOT NULL CHECK (price > 0),
    billing_cycle TEXT NOT NULL DEFAULT 'monthly' CHECK (billing_cycle IN ('weekly', 'monthly', 'quarterly', 'yearly')),
    renewal_date DATE NOT NULL,
    status TEXT NOT NULL DEFAULT 'active' CHECK (status IN ('active', 'cancelled')),
    notes TEXT NULL,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (user_id) REFERENCES users (id) ON DELETE CASCADE
);
CREATE TABLE IF NOT EXISTS debts (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL,
    person_name TEXT NOT NULL,
    kind TEXT NOT NULL CHECK (kind IN ('lent', 'borrowed', 'got_back', 'paid_back')),
    amount NUMERIC(12, 2) NOT NULL CHECK (amount > 0),
    note TEXT NULL,
    entry_date DATE NOT NULL,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (user_id) REFERENCES users (id) ON DELETE CASCADE
);
CREATE TABLE IF NOT EXISTS bank_payments (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL,
    ref_hash TEXT NOT NULL,
    direction TEXT NOT NULL,
    amount NUMERIC(12, 2) NOT NULL,
    payee TEXT NOT NULL,
    payee_key TEXT NULL,
    entry_date DATE NOT NULL,
    status TEXT NOT NULL,
    reason TEXT NULL,
    suggestion TEXT NULL,
    transaction_id INTEGER NULL,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(user_id, ref_hash),
    FOREIGN KEY (user_id) REFERENCES users (id) ON DELETE CASCADE,
    FOREIGN KEY (transaction_id) REFERENCES transactions (id) ON DELETE SET NULL
);
CREATE TABLE IF NOT EXISTS payee_rules (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL,
    payee_key TEXT NOT NULL,
    choice TEXT NOT NULL,
    UNIQUE(user_id, payee_key),
    FOREIGN KEY (user_id) REFERENCES users (id) ON DELETE CASCADE
);
CREATE TABLE IF NOT EXISTS message_links (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL UNIQUE,
    token_hash TEXT NOT NULL UNIQUE,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (user_id) REFERENCES users (id) ON DELETE CASCADE
);
CREATE TABLE IF NOT EXISTS notifications (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL,
    notif_type TEXT NOT NULL,
    title TEXT NOT NULL,
    message TEXT NOT NULL,
    severity TEXT NOT NULL DEFAULT 'info',
    dedup_key TEXT NULL,
    is_read INTEGER NOT NULL DEFAULT 0,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(user_id, dedup_key),
    FOREIGN KEY (user_id) REFERENCES users (id) ON DELETE CASCADE
);
CREATE TABLE IF NOT EXISTS user_settings (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL UNIQUE,
    currency_symbol TEXT NOT NULL DEFAULT '₹',
    theme TEXT NOT NULL DEFAULT 'light',
    notify_budget INTEGER NOT NULL DEFAULT 1,
    notify_recurring INTEGER NOT NULL DEFAULT 1,
    notify_subscriptions INTEGER NOT NULL DEFAULT 1,
    notify_goals INTEGER NOT NULL DEFAULT 1,
    notify_summary INTEGER NOT NULL DEFAULT 1,
    updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (user_id) REFERENCES users (id) ON DELETE CASCADE
);
CREATE TABLE IF NOT EXISTS expense_groups (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    description TEXT NULL,
    created_by INTEGER NOT NULL,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (created_by) REFERENCES users (id) ON DELETE CASCADE
);
CREATE TABLE IF NOT EXISTS group_members (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    group_id INTEGER NOT NULL,
    user_id INTEGER NULL,
    display_name TEXT NOT NULL,
    email TEXT NULL,
    added_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (group_id) REFERENCES expense_groups (id) ON DELETE CASCADE,
    FOREIGN KEY (user_id) REFERENCES users (id) ON DELETE SET NULL
);
CREATE TABLE IF NOT EXISTS group_expenses (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    group_id INTEGER NOT NULL,
    paid_by_member_id INTEGER NOT NULL,
    description TEXT NOT NULL,
    category TEXT NOT NULL DEFAULT 'Miscellaneous',
    amount NUMERIC(12, 2) NOT NULL CHECK (amount > 0),
    split_type TEXT NOT NULL DEFAULT 'equal',
    expense_date DATE NOT NULL,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (group_id) REFERENCES expense_groups (id) ON DELETE CASCADE,
    FOREIGN KEY (paid_by_member_id) REFERENCES group_members (id) ON DELETE CASCADE
);
CREATE TABLE IF NOT EXISTS group_splits (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    group_expense_id INTEGER NOT NULL,
    member_id INTEGER NOT NULL,
    share_amount NUMERIC(12, 2) NOT NULL,
    FOREIGN KEY (group_expense_id) REFERENCES group_expenses (id) ON DELETE CASCADE,
    FOREIGN KEY (member_id) REFERENCES group_members (id) ON DELETE CASCADE
);
CREATE TABLE IF NOT EXISTS group_settlements (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    group_id INTEGER NOT NULL,
    from_member_id INTEGER NOT NULL,
    to_member_id INTEGER NOT NULL,
    amount NUMERIC(12, 2) NOT NULL CHECK (amount > 0),
    settled_date DATE NOT NULL,
    note TEXT NULL,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (group_id) REFERENCES expense_groups (id) ON DELETE CASCADE,
    FOREIGN KEY (from_member_id) REFERENCES group_members (id) ON DELETE CASCADE,
    FOREIGN KEY (to_member_id) REFERENCES group_members (id) ON DELETE CASCADE
);
"""


def _translate_sql(query):
    """Translate MySQL parameterized placeholders & date funcs for SQLite test mode."""
    translated = query.replace("%s", "?")
    translated = re.sub(
        r"\bYEAR\(([^)]+)\)", r"CAST(strftime('%Y', \1) AS INTEGER)", translated
    )
    translated = re.sub(
        r"\bMONTH\(([^)]+)\)", r"CAST(strftime('%m', \1) AS INTEGER)", translated
    )
    translated = re.sub(
        r"\bDAY\(([^)]+)\)", r"CAST(strftime('%d', \1) AS INTEGER)", translated
    )
    return translated


def _normalize_row(row_dict):
    """Convert SQLite date/timestamp strings into Python date/datetime objects."""
    if row_dict is None:
        return None
    date_keys = {
        "transaction_date",
        "first_tx_date",
        "last_tx_date",
        "income_date",
        "next_due_date",
        "last_processed_date",
        "target_date",
        "renewal_date",
        "expense_date",
        "settled_date",
        "entry_date",
    }
    normalized = {}
    for key, val in row_dict.items():
        if key in date_keys and isinstance(val, str):
            normalized[key] = date.fromisoformat(val[:10])
        elif key in {"created_at", "updated_at"} and isinstance(val, str):
            try:
                normalized[key] = datetime.fromisoformat(val.replace("Z", ""))
            except ValueError:
                normalized[key] = val
        else:
            normalized[key] = val
    return normalized


class _SQLiteCursorWrapper:
    def __init__(self, conn):
        self._cursor = conn.cursor()

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        self._cursor.close()

    def execute(self, query, params=()):
        safe_params = tuple(
            p.isoformat() if isinstance(p, date) else (float(p) if hasattr(p, "quantize") else p)
            for p in params
        )
        try:
            self._cursor.execute(_translate_sql(query), safe_params)
        except sqlite3.IntegrityError as exc:
            raise pymysql.err.IntegrityError(str(exc)) from exc
        return self._cursor.rowcount

    def fetchone(self):
        row = self._cursor.fetchone()
        return _normalize_row(dict(row)) if row is not None else None

    def fetchall(self):
        return [_normalize_row(dict(row)) for row in self._cursor.fetchall()]

    @property
    def lastrowid(self):
        return self._cursor.lastrowid


class _SQLiteConnWrapper:
    def __init__(self, db_path):
        self._conn = sqlite3.connect(db_path)
        self._conn.row_factory = sqlite3.Row
        self._conn.execute("PRAGMA foreign_keys = ON;")

    def cursor(self):
        return _SQLiteCursorWrapper(self._conn)

    def commit(self):
        self._conn.commit()

    def rollback(self):
        self._conn.rollback()

    def close(self):
        self._conn.close()


@pytest.fixture()
def app(tmp_path, monkeypatch):
    """Create a fresh Flask test application with an isolated database."""
    if BACKEND == "sqlite":
        db_file = str(tmp_path / "test_expense_tracker.sqlite")
        raw = sqlite3.connect(db_file)
        raw.executescript(SQLITE_SCHEMA)
        raw.commit()
        raw.close()

        from flask import g

        def fake_get_db():
            if "db" not in g:
                g.db = _SQLiteConnWrapper(db_file)
            return g.db

        monkeypatch.setattr(db_module, "get_db", fake_get_db)
        monkeypatch.setattr(db_module, "check_db_connection", lambda _app: True)

        test_app = create_app(
            "testing",
            config_override={
                "SECRET_KEY": "pytest-secret-key",
                "WTF_CSRF_ENABLED": False,
                "SERVER_NAME": "localhost",
            },
        )
        yield test_app
        return

    # Real MySQL 8 testing backend (used in Docker & GitHub Actions CI)
    test_app = create_app(
        "testing",
        config_override={
            "SECRET_KEY": "pytest-secret-key",
            "WTF_CSRF_ENABLED": False,
            "SERVER_NAME": "localhost",
        },
    )
    with test_app.app_context():
        conn = db_module.get_db()
        with conn.cursor() as cursor:
            cursor.execute("SET FOREIGN_KEY_CHECKS = 0")
            for tbl in (
                "group_settlements",
                "group_splits",
                "group_expenses",
                "group_members",
                "expense_groups",
                "user_settings",
                "notifications",
                "subscriptions",
                "message_links",
                "payee_rules",
                "bank_payments",
                "debts",
                "audit_logs",
                "goals",
                "recurring_expenses",
                "income",
                "budgets",
                "transactions",
                "users",
            ):
                cursor.execute(f"TRUNCATE TABLE {tbl}")
            cursor.execute("SET FOREIGN_KEY_CHECKS = 1")
        conn.commit()

    yield test_app

    with test_app.app_context():
        conn = db_module.get_db()
        with conn.cursor() as cursor:
            cursor.execute("SET FOREIGN_KEY_CHECKS = 0")
            for tbl in (
                "group_settlements",
                "group_splits",
                "group_expenses",
                "group_members",
                "expense_groups",
                "user_settings",
                "notifications",
                "subscriptions",
                "message_links",
                "payee_rules",
                "bank_payments",
                "debts",
                "audit_logs",
                "goals",
                "recurring_expenses",
                "income",
                "budgets",
                "transactions",
                "users",
            ):
                cursor.execute(f"TRUNCATE TABLE {tbl}")
            cursor.execute("SET FOREIGN_KEY_CHECKS = 1")
        conn.commit()


@pytest.fixture()
def client(app):
    """Return a Flask test client."""
    return app.test_client()


@pytest.fixture()
def register_and_login(client):
    """Helper fixture to register a user and sign them in."""

    def _helper(
        first_name="Alice",
        last_name="Smith",
        email="alice@example.com",
        username="alice",
        password="Password123",
    ):
        client.post(
            "/register",
            data={
                "first_name": first_name,
                "last_name": last_name,
                "email": email,
                "username": username,
                "password": password,
                "confirm_password": password,
            },
            follow_redirects=True,
        )
        return client.post(
            "/login",
            data={"identifier": username, "password": password},
            follow_redirects=True,
        )

    return _helper


@pytest.fixture()
def add_expense_record(client):
    """Helper fixture to submit an expense via the real POST endpoint."""

    def _helper(amount, category, description, tx_date=None):
        return client.post(
            "/expenses/add",
            data={
                "amount": str(amount),
                "category": category,
                "description": description,
                "transaction_date": (tx_date or date.today()).isoformat(),
            },
            follow_redirects=True,
        )

    return _helper
