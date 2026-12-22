"""Shared domain constants for categories, styling, and sorting."""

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
