"""Expense management service with validation, filtering, and pagination."""

import math
from decimal import Decimal
from app.constants import ALLOWED_SORT_OPTIONS, CATEGORIES
from app.models import transaction_model


def add_expense(user_id, amount, category, description, transaction_date):
    """Create a new validated expense owned by user_id."""
    clean_amount = Decimal(str(amount)).quantize(Decimal("0.01"))
    if clean_amount <= 0:
        raise ValueError("Amount must be greater than zero.")
    if category not in CATEGORIES:
        raise ValueError("Invalid expense category.")
    clean_desc = description.strip()
    if not clean_desc:
        raise ValueError("Description cannot be blank.")

    return transaction_model.create_transaction(
        user_id=user_id,
        amount=clean_amount,
        category=category,
        description=clean_desc,
        transaction_date=transaction_date,
    )


def get_user_expense(transaction_id, user_id):
    """Fetch an expense strictly belonging to user_id."""
    return transaction_model.get_transaction_by_id(transaction_id, user_id)


def update_user_expense(
    transaction_id, user_id, amount, category, description, transaction_date
):
    """Update an expense only if it belongs to user_id. Returns bool."""
    existing = transaction_model.get_transaction_by_id(transaction_id, user_id)
    if not existing:
        return False

    clean_amount = Decimal(str(amount)).quantize(Decimal("0.01"))
    if clean_amount <= 0:
        raise ValueError("Amount must be greater than zero.")
    if category not in CATEGORIES:
        raise ValueError("Invalid expense category.")
    clean_desc = description.strip()
    if not clean_desc:
        raise ValueError("Description cannot be blank.")

    transaction_model.update_transaction(
        transaction_id=transaction_id,
        user_id=user_id,
        amount=clean_amount,
        category=category,
        description=clean_desc,
        transaction_date=transaction_date,
    )
    return True


def delete_user_expense(transaction_id, user_id):
    """Delete an expense only if it belongs to user_id. Returns bool."""
    affected = transaction_model.delete_transaction(transaction_id, user_id)
    return affected > 0


def get_expense_history(
    user_id,
    month=None,
    year=None,
    category=None,
    search=None,
    sort_by="date_desc",
    page=1,
    per_page=10,
):
    """Return paginated expenses, summary totals, and pagination metadata."""
    valid_month = int(month) if month and 1 <= int(month) <= 12 else None
    valid_year = int(year) if year and 1900 <= int(year) <= 2100 else None
    valid_category = category if category in CATEGORIES else None
    clean_search = search.strip() if search and search.strip() else None
    valid_sort = sort_by if sort_by in ALLOWED_SORT_OPTIONS else "date_desc"
    current_page = max(1, int(page or 1))
    page_size = max(1, min(100, int(per_page or 10)))

    summary = transaction_model.summarize_filtered_transactions(
        user_id=user_id,
        month=valid_month,
        year=valid_year,
        category=valid_category,
        search=clean_search,
    )
    total_count = int(summary["tx_count"] or 0)
    total_amount = float(summary["total_amount"] or 0)
    total_pages = max(1, math.ceil(total_count / page_size))

    if current_page > total_pages:
        current_page = total_pages

    offset = (current_page - 1) * page_size
    transactions = transaction_model.list_transactions(
        user_id=user_id,
        month=valid_month,
        year=valid_year,
        category=valid_category,
        search=clean_search,
        sort_by=valid_sort,
        limit=page_size,
        offset=offset,
    )

    available_years = transaction_model.get_available_years(user_id)

    return {
        "transactions": transactions,
        "total_count": total_count,
        "total_amount": total_amount,
        "page": current_page,
        "per_page": page_size,
        "total_pages": total_pages,
        "has_prev": current_page > 1,
        "has_next": current_page < total_pages,
        "available_years": available_years,
        "filters": {
            "month": valid_month,
            "year": valid_year,
            "category": valid_category or "",
            "search": clean_search or "",
            "sort": valid_sort,
        },
    }
