"""Zero-setup local preview launcher using a persistent SQLite file (v2.0 schema).

IMPORTANT: The production application (app/, run.py, Dockerfile, CI/CD) remains
100% MySQL 8.0. This script exists solely for quick local UI previews when
neither Docker Desktop nor local MySQL credentials are configured.
"""

import os
import re
import sqlite3
import sys
from datetime import date, datetime, timedelta

ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT_DIR not in sys.path:
    sys.path.insert(0, ROOT_DIR)

from flask import g  # noqa: E402
import pymysql  # noqa: E402
from werkzeug.security import generate_password_hash  # noqa: E402
from app import create_app  # noqa: E402
from app import db as db_module  # noqa: E402

DB_PATH = os.path.join(ROOT_DIR, "local_preview.db")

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


class _CursorWrapper:
    def __init__(self, conn):
        self._cursor = conn.cursor()

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        self._cursor.close()

    def execute(self, query, params=()):
        safe_params = tuple(
            p.isoformat()
            if isinstance(p, date)
            else (float(p) if hasattr(p, "quantize") else p)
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


class _ConnWrapper:
    def __init__(self, path):
        self._conn = sqlite3.connect(path)
        self._conn.row_factory = sqlite3.Row
        self._conn.execute("PRAGMA foreign_keys = ON;")

    def cursor(self):
        return _CursorWrapper(self._conn)

    def commit(self):
        self._conn.commit()

    def rollback(self):
        self._conn.rollback()

    def close(self):
        self._conn.close()


def _init_and_seed_db():
    conn = sqlite3.connect(DB_PATH)
    conn.executescript(SQLITE_SCHEMA)
    cur = conn.cursor()

    existing_user = cur.execute("SELECT id FROM users WHERE username = 'demo'").fetchone()
    if not existing_user:
        cur.execute(
            """
            INSERT INTO users (first_name, last_name, email, username, password_hash)
            VALUES (?, ?, ?, ?, ?)
            """,
            (
                "Demo",
                "User",
                "demo@expensetracker.local",
                "demo",
                generate_password_hash("Demo1234"),
            ),
        )
        uid = cur.lastrowid
    else:
        uid = existing_user[0]

    today = date.today()
    y = today.year
    prev_y = y - 1

    if cur.execute("SELECT COUNT(*) FROM transactions WHERE user_id = ?", (uid,)).fetchone()[0] == 0:
        samples = [
            (uid, 12000.00, "Rent", "Monthly apartment rent", today.replace(day=1)),
            (uid, 1850.50, "Groceries", "Supermarket weekly basket", today.replace(day=min(3, today.day))),
            (uid, 640.00, "Food", "Dinner with friends", today.replace(day=min(6, today.day))),
            (uid, 950.00, "Bills and Taxes", "Electricity & broadband bill", today.replace(day=min(10, today.day))),
            (uid, 420.00, "Transportation", "Metro pass & cab rides", today.replace(day=min(14, today.day))),
            (uid, 4299.00, "Clothing", "Winter jacket & shoes (spike)", today.replace(day=min(18, today.day))),
            (uid, 380.00, "Food", "Coffee & snacks", today - timedelta(days=1)),
            (uid, 12000.00, "Rent", "Apartment rent", date(y, 1, 1)),
            (uid, 3200.00, "Groceries", "Monthly pantry restock", date(y, 1, 12)),
            (uid, 1550.00, "Food", "Dining & takeaways", date(y, 2, 14)),
            (uid, 12000.00, "Rent", "Apartment rent", date(y, 3, 1)),
            (uid, 4800.00, "Vacations", "Weekend hill trip", date(y, 4, 19)),
            (uid, 2100.00, "Household", "Kitchen appliances", date(y, 5, 8)),
            (uid, 12000.00, "Rent", "Apartment rent", date(y, 6, 1)),
            (uid, 1900.00, "Bills and Taxes", "Mobile & utilities", date(y, 7, 15)),
            (uid, 2650.00, "Transportation", "Fuel & service", date(y, 8, 22)),
            (uid, 3400.00, "Clothing", "Festive wear", date(y, 9, 10)),
            (uid, 12000.00, "Rent", "Apartment rent", date(y, 10, 1)),
            (uid, 2900.00, "Groceries", "Supermarket groceries", date(y, 11, 16)),
            (uid, 11000.00, "Rent", "Previous year rent", date(prev_y, 1, 1)),
            (uid, 2400.00, "Groceries", "Monthly groceries", date(prev_y, 2, 10)),
            (uid, 3900.00, "Vacations", "Train tickets", date(prev_y, 4, 21)),
            (uid, 11000.00, "Rent", "Previous year rent", date(prev_y, 6, 1)),
            (uid, 1800.00, "Food", "Restaurant dining", date(prev_y, 8, 12)),
            (uid, 2200.00, "Bills and Taxes", "Utility bills", date(prev_y, 10, 9)),
            (uid, 11000.00, "Rent", "Previous year rent", date(prev_y, 12, 1)),
        ]
        cur.executemany(
            "INSERT INTO transactions (user_id, amount, category, description, transaction_date) VALUES (?, ?, ?, ?, ?)",
            [(u, a, c, d, dt.isoformat()) for u, a, c, d, dt in samples],
        )

    # Seed v2.0 tables idempotently
    if cur.execute("SELECT COUNT(*) FROM budgets WHERE user_id = ?", (uid,)).fetchone()[0] == 0:
        cur.executemany(
            "INSERT INTO budgets (user_id, category, monthly_limit, alert_threshold) VALUES (?, ?, ?, ?)",
            [
                (uid, "ALL", 25000.00, 80),
                (uid, "Food", 2500.00, 75),
                (uid, "Groceries", 4000.00, 80),
                (uid, "Clothing", 3500.00, 80),
                (uid, "Transportation", 1500.00, 80),
            ],
        )

    if cur.execute("SELECT COUNT(*) FROM income WHERE user_id = ?", (uid,)).fetchone()[0] == 0:
        income_rows = [
            (uid, 45000.00, "Salary", "Monthly software engineer salary", today.replace(day=1)),
            (uid, 8500.00, "Freelance", "DevOps consulting sprint", today.replace(day=min(5, today.day))),
            (uid, 45000.00, "Salary", "Monthly salary", date(y, 11, 1)),
            (uid, 45000.00, "Salary", "Monthly salary", date(y, 10, 1)),
            (uid, 12000.00, "Investment", "Mutual fund dividend", date(y, 9, 15)),
            (uid, 45000.00, "Salary", "Monthly salary", date(y, 8, 1)),
            (uid, 45000.00, "Salary", "Monthly salary", date(y, 6, 1)),
            (uid, 45000.00, "Salary", "Monthly salary", date(y, 3, 1)),
            (uid, 45000.00, "Salary", "Monthly salary", date(y, 1, 1)),
        ]
        cur.executemany(
            "INSERT INTO income (user_id, amount, source, description, income_date) VALUES (?, ?, ?, ?, ?)",
            [(u, a, s, d, dt.isoformat()) for u, a, s, d, dt in income_rows],
        )

    if cur.execute("SELECT COUNT(*) FROM recurring_expenses WHERE user_id = ?", (uid,)).fetchone()[0] == 0:
        rec_rows = [
            (uid, 12000.00, "Rent", "Apartment Rent Auto-Reminder", "monthly", today + timedelta(days=9), 1),
            (uid, 649.00, "Bills and Taxes", "Cloud Streaming Bundle", "monthly", today, 1),
            (uid, 999.00, "Bills and Taxes", "Fiber Broadband Plan", "monthly", today - timedelta(days=2), 1),
            (uid, 2999.00, "Household", "Annual Domain & Cloud Backup", "yearly", today + timedelta(days=45), 1),
        ]
        cur.executemany(
            """INSERT INTO recurring_expenses
               (user_id, amount, category, description, frequency, next_due_date, is_active)
               VALUES (?, ?, ?, ?, ?, ?, ?)""",
            [(u, a, c, d, f, dt.isoformat(), act) for u, a, c, d, f, dt, act in rec_rows],
        )

    if cur.execute("SELECT COUNT(*) FROM goals WHERE user_id = ?", (uid,)).fetchone()[0] == 0:
        goal_rows = [
            (uid, "Emergency Fund (6 mo)", 150000.00, 92000.00, today + timedelta(days=210), "bi-shield-check", "#0d9488"),
            (uid, "MacBook / Dev Workstation", 120000.00, 68000.00, today + timedelta(days=150), "bi-laptop", "#2563eb"),
            (uid, "International Trip", 80000.00, 26500.00, today + timedelta(days=300), "bi-airplane", "#7c3aed"),
        ]
        cur.executemany(
            """INSERT INTO goals
               (user_id, title, target_amount, current_amount, target_date, icon, color)
               VALUES (?, ?, ?, ?, ?, ?, ?)""",
            [(u, t, tgt, cur_a, dt.isoformat(), ic, col) for u, t, tgt, cur_a, dt, ic, col in goal_rows],
        )

    if cur.execute("SELECT COUNT(*) FROM audit_logs WHERE user_id = ?", (uid,)).fetchone()[0] == 0:
        audit_rows = [
            (uid, "auth.login", "Signed in from local preview workspace"),
            (uid, "budget.saved", "Configured overall monthly budget of 25,000.00"),
            (uid, "goal.contributed", "Added contribution to Emergency Fund (6 mo)"),
            (uid, "income.added", "Recorded monthly salary income stream"),
        ]
        cur.executemany(
            "INSERT INTO audit_logs (user_id, action, details) VALUES (?, ?, ?)",
            audit_rows,
        )

    if cur.execute("SELECT COUNT(*) FROM subscriptions WHERE user_id = ?", (uid,)).fetchone()[0] == 0:
        sub_rows = [
            (uid, "Netflix UHD", "Bills and Taxes", 649.00, "monthly", today + timedelta(days=3), "active", "Family 4K plan"),
            (uid, "Spotify Duo", "Miscellaneous", 149.00, "monthly", today + timedelta(days=11), "active", "Music streaming"),
            (uid, "GitHub Pro", "Household", 340.00, "monthly", today + timedelta(days=5), "active", "Developer tools"),
            (uid, "Cloud Storage 2TB", "Bills and Taxes", 6500.00, "yearly", today + timedelta(days=90), "active", "Annual backup"),
        ]
        cur.executemany(
            """INSERT INTO subscriptions
               (user_id, name, category, price, billing_cycle, renewal_date, status, notes)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
            [(u, n, c, p, cy, rd.isoformat(), st, nt) for u, n, c, p, cy, rd, st, nt in sub_rows],
        )

    if cur.execute("SELECT COUNT(*) FROM expense_groups WHERE created_by = ?", (uid,)).fetchone()[0] == 0:
        cur.execute(
            "INSERT INTO expense_groups (name, description, created_by) VALUES (?, ?, ?)",
            ("Goa Trip Squad", "Weekend beach trip shared expenses", uid),
        )
        gid = cur.lastrowid
        cur.execute(
            "INSERT INTO group_members (group_id, user_id, display_name, email) VALUES (?, ?, ?, ?)",
            (gid, uid, "Demo User", "demo@expensetracker.local"),
        )
        m1 = cur.lastrowid
        cur.execute(
            "INSERT INTO group_members (group_id, user_id, display_name, email) VALUES (?, ?, ?, ?)",
            (gid, None, "Aarav Patel", "aarav@example.com"),
        )
        m2 = cur.lastrowid
        cur.execute(
            "INSERT INTO group_members (group_id, user_id, display_name, email) VALUES (?, ?, ?, ?)",
            (gid, None, "Priya Nair", "priya@example.com"),
        )
        m3 = cur.lastrowid
        cur.execute(
            """INSERT INTO group_expenses
               (group_id, paid_by_member_id, description, category, amount, split_type, expense_date)
               VALUES (?, ?, ?, ?, ?, ?, ?)""",
            (gid, m1, "Beachside Villa (2 nights)", "Vacations", 9000.00, "equal", (today - timedelta(days=5)).isoformat()),
        )
        e1 = cur.lastrowid
        cur.executemany(
            "INSERT INTO group_splits (group_expense_id, member_id, share_amount) VALUES (?, ?, ?)",
            [(e1, m1, 3000.00), (e1, m2, 3000.00), (e1, m3, 3000.00)],
        )
        cur.execute(
            """INSERT INTO group_expenses
               (group_id, paid_by_member_id, description, category, amount, split_type, expense_date)
               VALUES (?, ?, ?, ?, ?, ?, ?)""",
            (gid, m2, "Seafood Dinner & Scooters", "Food", 3000.00, "equal", (today - timedelta(days=4)).isoformat()),
        )
        e2 = cur.lastrowid
        cur.executemany(
            "INSERT INTO group_splits (group_expense_id, member_id, share_amount) VALUES (?, ?, ?)",
            [(e2, m1, 1000.00), (e2, m2, 1000.00), (e2, m3, 1000.00)],
        )

    conn.commit()
    conn.close()


def main():
    _init_and_seed_db()

    def local_get_db():
        if "db" not in g:
            g.db = _ConnWrapper(DB_PATH)
        return g.db

    db_module.get_db = local_get_db
    db_module.check_db_connection = lambda _app: True

    app = create_app(
        "development",
        config_override={
            "SECRET_KEY": os.environ.get("SECRET_KEY", "local-preview-dev-secret"),
            "MAIL_SUPPRESS_SEND": True,
        },
    )

    port = int(os.environ.get("APP_PORT", "5000"))
    print("=" * 66)
    print("  Personal Expense Tracker v2.0 (FinPulse Suite) — Local Preview")
    print(f"  URL    : http://127.0.0.1:{port}")
    print(f"  Metrics: http://127.0.0.1:{port}/metrics")
    print("  Demo   : username=demo  password=Demo1234")
    print("  DB     : local_preview.db (persistent SQLite preview)")
    print("=" * 66)
    app.run(host="127.0.0.1", port=port, debug=False, use_reloader=False)


if __name__ == "__main__":
    main()
