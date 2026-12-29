"""Dashboard KPI and interactive analytics dataset builders backed by MySQL."""

import calendar
from datetime import date
from app.constants import CATEGORY_COLORS, MONTH_NAMES
from app.models import transaction_model

SHORT_MONTHS = [name[:3] for _, name in MONTH_NAMES]


def _monthly_series(user_id, year):
    """Build a 12-element monthly float list indexed Jan..Dec."""
    return _to_monthly_values(transaction_model.get_monthly_totals(user_id, year))


def _sum_total(rows):
    return round(float(sum(row["total"] or 0 for row in rows)), 2)


def _sum_count(rows):
    return sum(int(row["tx_count"] or 0) for row in rows)


def _to_monthly_values(rows):
    """Place monthly total rows into a 12-element list indexed Jan..Dec."""
    totals = [0.0] * 12
    for row in rows:
        idx = int(row["tx_month"]) - 1
        if 0 <= idx < 12:
            totals[idx] = round(float(row["total"] or 0), 2)
    return totals


def get_dashboard_data(user_id, reference_date=None):
    """Compute live dashboard KPI cards, recent transactions, and overview charts."""
    today = reference_date or date.today()
    lifetime_stats = transaction_model.get_user_lifetime_stats(user_id)
    month_categories = transaction_model.get_category_totals(
        user_id, year=today.year, month=today.month
    )
    overall_categories = (
        month_categories
        if month_categories
        else transaction_model.get_category_totals(user_id)
    )
    recent_transactions = transaction_model.get_recent_transactions(user_id, limit=6)

    top_category = overall_categories[0]["category"] if overall_categories else None
    top_category_amount = (
        round(float(overall_categories[0]["total"]), 2) if overall_categories else 0.0
    )

    category_labels = [row["category"] for row in month_categories]
    category_values = [round(float(row["total"] or 0), 2) for row in month_categories]
    category_colors = [
        CATEGORY_COLORS.get(label, "#64748b") for label in category_labels
    ]

    # Month and year totals come from rows already fetched, saving two queries
    monthly_rows = transaction_model.get_monthly_totals(user_id, today.year)
    monthly_values = _to_monthly_values(monthly_rows)

    return {
        "current_month_label": today.strftime("%B %Y"),
        "current_year": today.year,
        "month_total": _sum_total(month_categories),
        "month_tx_count": _sum_count(month_categories),
        "year_total": _sum_total(monthly_rows),
        "year_tx_count": _sum_count(monthly_rows),
        "total_transactions": int(lifetime_stats["tx_count"] or 0),
        "top_category": top_category,
        "top_category_amount": top_category_amount,
        "top_category_is_current_month": bool(month_categories),
        "recent_transactions": recent_transactions,
        "category_chart": {
            "labels": category_labels,
            "values": category_values,
            "colors": category_colors,
        },
        "monthly_chart": {
            "labels": SHORT_MONTHS,
            "values": monthly_values,
        },
    }


def get_analytics_payload(user_id, year=None, month=None):
    """Build aggregated payloads for all five Expense Analytics charts."""
    today = date.today()
    selected_year = int(year) if year and 1900 <= int(year) <= 2100 else today.year
    selected_month = int(month) if month and 1 <= int(month) <= 12 else today.month
    previous_year = selected_year - 1

    # 1. Category-wise pie chart (selected year)
    cat_year_rows = transaction_model.get_category_totals(user_id, year=selected_year)
    cat_labels = [row["category"] for row in cat_year_rows]
    cat_values = [round(float(row["total"] or 0), 2) for row in cat_year_rows]
    cat_counts = [int(row["tx_count"] or 0) for row in cat_year_rows]
    cat_colors = [CATEGORY_COLORS.get(label, "#64748b") for label in cat_labels]

    # 2 & 3. Monthly bar & current vs previous year comparison
    current_year_monthly = _monthly_series(user_id, selected_year)
    prev_year_monthly = _monthly_series(user_id, previous_year)

    # 4. Daily expense line chart (selected year & month)
    days_in_month = calendar.monthrange(selected_year, selected_month)[1]
    daily_rows = transaction_model.get_daily_totals(
        user_id, selected_year, selected_month
    )
    daily_values = [0.0] * days_in_month
    for row in daily_rows:
        idx = int(row["tx_day"]) - 1
        if 0 <= idx < days_in_month:
            daily_values[idx] = round(float(row["total"] or 0), 2)
    daily_labels = [str(day) for day in range(1, days_in_month + 1)]

    # 5. Category-wise spending comparison (current year vs previous year)
    prev_cat_rows = transaction_model.get_category_totals(user_id, year=previous_year)
    prev_cat_map = {
        row["category"]: round(float(row["total"] or 0), 2) for row in prev_cat_rows
    }
    curr_cat_map = {
        row["category"]: round(float(row["total"] or 0), 2) for row in cat_year_rows
    }
    all_categories_seen = sorted(
        set(curr_cat_map.keys()) | set(prev_cat_map.keys()),
        key=lambda c: (curr_cat_map.get(c, 0.0) + prev_cat_map.get(c, 0.0)),
        reverse=True,
    )

    year_total = round(sum(current_year_monthly), 2)
    prev_year_total = round(sum(prev_year_monthly), 2)
    month_total = round(sum(daily_values), 2)

    return {
        "selected_year": selected_year,
        "previous_year": previous_year,
        "selected_month": selected_month,
        "selected_month_name": calendar.month_name[selected_month],
        "summary": {
            "year_total": year_total,
            "prev_year_total": prev_year_total,
            "month_total": month_total,
            "top_category": cat_labels[0] if cat_labels else None,
            "avg_monthly": round(year_total / 12.0, 2),
        },
        "category_pie": {
            "labels": cat_labels,
            "values": cat_values,
            "counts": cat_counts,
            "colors": cat_colors,
        },
        "monthly_bar": {
            "labels": SHORT_MONTHS,
            "values": current_year_monthly,
        },
        "year_comparison": {
            "labels": SHORT_MONTHS,
            "current_year": selected_year,
            "previous_year": previous_year,
            "current_values": current_year_monthly,
            "previous_values": prev_year_monthly,
        },
        "daily_line": {
            "labels": daily_labels,
            "values": daily_values,
        },
        "category_comparison": {
            "labels": all_categories_seen,
            "current_values": [curr_cat_map.get(c, 0.0) for c in all_categories_seen],
            "previous_values": [prev_cat_map.get(c, 0.0) for c in all_categories_seen],
        },
    }
