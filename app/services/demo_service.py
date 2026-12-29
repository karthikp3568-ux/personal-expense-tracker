"""Idempotent demo-account provisioning and sample data seeding service.

Works identically against MySQL 8.0 and the offline SQLite preview/test harness.
"""

from datetime import date, timedelta
from decimal import Decimal
from werkzeug.security import generate_password_hash
from app.models import (
    audit_model,
    budget_model,
    goal_model,
    income_model,
    recurring_model,
    shared_model,
    subscription_model,
    transaction_model,
    user_model,
)

DEMO_USERNAME = "demo"
DEMO_EMAIL = "demo@expensetracker.local"
DEMO_PASSWORD = "Demo1234"


def ensure_demo_account():
    """Return the demo user dict, creating and seeding it idempotently if empty."""
    demo_user = user_model.get_user_by_username(DEMO_USERNAME)
    if not demo_user:
        uid = user_model.create_user(
            first_name="Demo",
            last_name="User",
            email=DEMO_EMAIL,
            username=DEMO_USERNAME,
            password_hash=generate_password_hash(DEMO_PASSWORD),
        )
        demo_user = user_model.get_user_by_id(uid)
    else:
        uid = demo_user["id"]

    today = date.today()
    y = today.year
    prev_y = y - 1

    # Seed expenses only when demo user has no transactions yet
    stats = transaction_model.get_user_lifetime_stats(uid)
    if int(stats["tx_count"] or 0) == 0:
        samples = [
            (Decimal("12000.00"), "Rent", "Monthly apartment rent", today.replace(day=1)),
            (
                Decimal("1850.50"),
                "Groceries",
                "Supermarket weekly basket",
                today.replace(day=min(3, today.day)),
            ),
            (
                Decimal("640.00"),
                "Food",
                "Dinner with friends",
                today.replace(day=min(6, today.day)),
            ),
            (
                Decimal("950.00"),
                "Bills and Taxes",
                "Electricity & broadband bill",
                today.replace(day=min(10, today.day)),
            ),
            (
                Decimal("420.00"),
                "Transportation",
                "Metro pass & cab rides",
                today.replace(day=min(14, today.day)),
            ),
            (
                Decimal("4299.00"),
                "Clothing",
                "Winter jacket & shoes (spike)",
                today.replace(day=min(18, today.day)),
            ),
            (Decimal("380.00"), "Food", "Coffee & snacks", today - timedelta(days=1)),
            (Decimal("12000.00"), "Rent", "Apartment rent", date(y, 1, 1)),
            (Decimal("3200.00"), "Groceries", "Monthly pantry restock", date(y, 1, 12)),
            (Decimal("1550.00"), "Food", "Dining & takeaways", date(y, 2, 14)),
            (Decimal("4800.00"), "Vacations", "Weekend hill trip", date(y, 4, 19)),
            (Decimal("2100.00"), "Household", "Kitchen appliances", date(y, 5, 8)),
            (Decimal("1900.00"), "Bills and Taxes", "Mobile & utilities", date(y, 7, 15)),
            (Decimal("2650.00"), "Transportation", "Fuel & service", date(y, 8, 22)),
            (Decimal("11000.00"), "Rent", "Previous year rent", date(prev_y, 1, 1)),
            (Decimal("3900.00"), "Vacations", "Train tickets", date(prev_y, 4, 21)),
            (Decimal("11000.00"), "Rent", "Previous year rent", date(prev_y, 6, 1)),
        ]
        for amount, category, desc, tx_date in samples:
            transaction_model.create_transaction(uid, amount, category, desc, tx_date)

    # Seed budgets idempotently
    if not budget_model.list_budgets(uid):
        for cat, limit_val, threshold in [
            ("ALL", Decimal("25000.00"), 80),
            ("Food", Decimal("2500.00"), 75),
            ("Groceries", Decimal("4000.00"), 80),
            ("Clothing", Decimal("3500.00"), 80),
            ("Transportation", Decimal("1500.00"), 80),
        ]:
            budget_model.upsert_budget(uid, cat, limit_val, threshold)

    # Seed income idempotently
    if not income_model.list_income(uid, limit=1):
        for amount, source, desc, inc_date in [
            (Decimal("45000.00"), "Salary", "Monthly software engineer salary", today.replace(day=1)),
            (Decimal("8500.00"), "Freelance", "DevOps consulting sprint", today.replace(day=min(5, today.day))),
            (Decimal("45000.00"), "Salary", "Monthly salary", date(y, 1, 1)),
            (Decimal("12000.00"), "Investment", "Mutual fund dividend", date(y, 6, 15)),
        ]:
            income_model.create_income(uid, amount, source, desc, inc_date)

    # Seed recurring bills idempotently
    if not recurring_model.list_recurring(uid):
        recurring_model.create_recurring(
            uid, Decimal("12000.00"), "Rent", "Apartment Rent Auto-Reminder", "monthly", today + timedelta(days=9)
        )
        recurring_model.create_recurring(
            uid, Decimal("649.00"), "Bills and Taxes", "Cloud Streaming Bundle", "monthly", today
        )
        recurring_model.create_recurring(
            uid, Decimal("999.00"), "Bills and Taxes", "Fiber Broadband Plan", "monthly", today - timedelta(days=2)
        )

    # Seed subscriptions idempotently
    if not subscription_model.list_subscriptions(uid):
        subscription_model.create_subscription(
            uid, "Netflix UHD", "Bills and Taxes", Decimal("649.00"), "monthly", today + timedelta(days=3), "Family 4K"
        )
        subscription_model.create_subscription(
            uid, "Spotify Duo", "Miscellaneous", Decimal("149.00"), "monthly", today + timedelta(days=11), "Music"
        )
        subscription_model.create_subscription(
            uid, "GitHub Pro", "Household", Decimal("340.00"), "monthly", today + timedelta(days=5), "Dev tools"
        )

    # Seed savings goals idempotently
    if not goal_model.list_goals(uid):
        goal_model.create_goal(
            uid, "Emergency Fund (6 mo)", Decimal("150000.00"), today + timedelta(days=210),
            Decimal("92000.00"), "bi-shield-check", "#0d9488",
        )
        goal_model.create_goal(
            uid, "MacBook / Dev Workstation", Decimal("120000.00"), today + timedelta(days=150),
            Decimal("68000.00"), "bi-laptop", "#2563eb",
        )
        goal_model.create_goal(
            uid, "International Trip", Decimal("80000.00"), today + timedelta(days=300),
            Decimal("26500.00"), "bi-airplane", "#7c3aed",
        )

    # Seed a shared expense group idempotently
    if not shared_model.list_user_groups(uid):
        gid = shared_model.create_group("Goa Trip Squad", "Weekend beach trip shared expenses", uid)
        members = shared_model.list_members(gid)
        m1 = members[0]["id"]
        m2 = shared_model.add_member(gid, "Aarav Patel", "aarav@example.com")
        m3 = shared_model.add_member(gid, "Priya Nair", "priya@example.com")
        shared_model.create_group_expense(
            gid, m1, "Beachside Villa (2 nights)", "Vacations", Decimal("9000.00"),
            "equal", today - timedelta(days=5),
            [(m1, Decimal("3000.00")), (m2, Decimal("3000.00")), (m3, Decimal("3000.00"))],
        )
        shared_model.create_group_expense(
            gid, m2, "Seafood Dinner & Scooters", "Food", Decimal("3000.00"),
            "equal", today - timedelta(days=4),
            [(m1, Decimal("1000.00")), (m2, Decimal("1000.00")), (m3, Decimal("1000.00"))],
        )

    audit_model.log_event(uid, "auth.demo_ready", "Demo workspace ready for test run")
    return demo_user


FRESH_DEMO_USERNAME = "demo_fresh"
FRESH_DEMO_EMAIL = "fresh@expensetracker.local"
FRESH_DEMO_PASSWORD = "Fresh1234"


def ensure_fresh_demo_account(reset=True):
    """Return a clean zero-data demo account for step-by-step progression testing."""
    from app.db import execute

    fresh_user = user_model.get_user_by_username(FRESH_DEMO_USERNAME)
    if not fresh_user:
        uid = user_model.create_user(
            first_name="Fresh",
            last_name="Starter",
            email=FRESH_DEMO_EMAIL,
            username=FRESH_DEMO_USERNAME,
            password_hash=generate_password_hash(FRESH_DEMO_PASSWORD),
        )
        fresh_user = user_model.get_user_by_id(uid)
    else:
        uid = fresh_user["id"]

    if reset:
        for table in (
            "notifications",
            "audit_logs",
            "goals",
            "subscriptions",
            "debts",
            "recurring_expenses",
            "income",
            "budgets",
            "transactions",
        ):
            execute(f"DELETE FROM {table} WHERE user_id = %s", (uid,))
        execute("DELETE FROM expense_groups WHERE created_by = %s", (uid,))
        execute("DELETE FROM user_settings WHERE user_id = %s", (uid,))

    return fresh_user
