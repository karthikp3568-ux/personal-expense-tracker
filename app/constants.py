"""Shared domain constants for categories, income sources, goals, and sorting."""

CATEGORIES = [
    "Miscellaneous",
    "Food",
    "Transportation",
    "Groceries",
    "Clothing",
    "Household",
    "Rent",
    "Bills and Taxes",
    "Vacations",
]

CATEGORY_CHOICES = [(cat, cat) for cat in CATEGORIES]

BUDGET_CATEGORIES = ["ALL"] + CATEGORIES
BUDGET_CATEGORY_CHOICES = [("ALL", "Overall Monthly Budget")] + CATEGORY_CHOICES

INCOME_SOURCES = [
    "Salary",
    "Freelance",
    "Investment",
    "Gift",
    "Refund",
    "Other",
]

INCOME_SOURCE_CHOICES = [(src, src) for src in INCOME_SOURCES]

INCOME_ICONS = {
    "Salary": "bi-briefcase",
    "Freelance": "bi-laptop",
    "Investment": "bi-graph-up-arrow",
    "Gift": "bi-gift",
    "Refund": "bi-arrow-return-left",
    "Other": "bi-cash-stack",
}

RECURRING_FREQUENCIES = [
    ("daily", "Daily"),
    ("weekly", "Weekly"),
    ("monthly", "Monthly"),
    ("yearly", "Yearly"),
]

VALID_FREQUENCIES = [f[0] for f in RECURRING_FREQUENCIES]

GOAL_ICON_CHOICES = [
    ("bi-piggy-bank", "Savings"),
    ("bi-airplane", "Travel"),
    ("bi-laptop", "Tech / Gear"),
    ("bi-house-heart", "Home"),
    ("bi-car-front", "Vehicle"),
    ("bi-mortarboard", "Education"),
    ("bi-shield-check", "Emergency Fund"),
    ("bi-heart-pulse", "Health"),
]

GOAL_COLORS = [
    ("#2563eb", "Electric Blue"),
    ("#0d9488", "Teal"),
    ("#7c3aed", "Violet"),
    ("#ec4899", "Magenta"),
    ("#f97316", "Amber Orange"),
    ("#10b981", "Emerald"),
]

CATEGORY_ICONS = {
    "Miscellaneous": "bi-grid",
    "Food": "bi-cup-hot",
    "Transportation": "bi-bus-front",
    "Groceries": "bi-basket2",
    "Clothing": "bi-bag",
    "Household": "bi-house-gear",
    "Rent": "bi-building",
    "Bills and Taxes": "bi-receipt",
    "Vacations": "bi-airplane",
    "ALL": "bi-wallet2",
}

CATEGORY_COLORS = {
    "Miscellaneous": "#64748b",
    "Food": "#f97316",
    "Transportation": "#0ea5e9",
    "Groceries": "#10b981",
    "Clothing": "#ec4899",
    "Household": "#8b5cf6",
    "Rent": "#2563eb",
    "Bills and Taxes": "#ef4444",
    "Vacations": "#14b8a6",
    "ALL": "#2563eb",
}

MONTH_NAMES = [
    (1, "January"),
    (2, "February"),
    (3, "March"),
    (4, "April"),
    (5, "May"),
    (6, "June"),
    (7, "July"),
    (8, "August"),
    (9, "September"),
    (10, "October"),
    (11, "November"),
    (12, "December"),
]

# Strictly allow-listed SQL ORDER BY clauses to prevent SQL injection
ALLOWED_SORT_OPTIONS = {
    "date_desc": "transaction_date DESC, id DESC",
    "date_asc": "transaction_date ASC, id ASC",
    "amount_desc": "amount DESC, transaction_date DESC",
    "amount_asc": "amount ASC, transaction_date ASC",
}

SORT_LABELS = [
    ("date_desc", "Date (Newest First)"),
    ("date_asc", "Date (Oldest First)"),
    ("amount_desc", "Amount (Highest First)"),
    ("amount_asc", "Amount (Lowest First)"),
]

SUBSCRIPTION_CYCLES = [
    ("weekly", "Weekly"),
    ("monthly", "Monthly"),
    ("quarterly", "Quarterly"),
    ("yearly", "Yearly"),
]

VALID_SUBSCRIPTION_CYCLES = [c[0] for c in SUBSCRIPTION_CYCLES]

CURRENCY_CHOICES = [
    ("₹", "INR (₹) — Indian Rupee"),
    ("$", "USD ($) — US Dollar"),
    ("€", "EUR (€) — Euro"),
    ("£", "GBP (£) — British Pound"),
    ("¥", "JPY (¥) — Japanese Yen"),
    ("A$", "AUD (A$) — Australian Dollar"),
    ("C$", "CAD (C$) — Canadian Dollar"),
]

VALID_CURRENCIES = [c[0] for c in CURRENCY_CHOICES]

THEME_CHOICES = [
    ("light", "Light (Clean Financial)"),
    ("dark", "Dark (Cyber-Slate)"),
]

VALID_THEMES = [t[0] for t in THEME_CHOICES]
