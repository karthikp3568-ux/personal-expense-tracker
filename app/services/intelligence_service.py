"""Pure-Python statistical financial intelligence engine backed by live SQL data.

Computes budget health, cashflow trends, blended spend forecasts, anomaly
detection, category momentum, upcoming bills, financial health score, and
actionable data-driven recommendations with zero external API dependencies.
"""

import calendar
import math
from collections import defaultdict
from datetime import date, timedelta
from app.constants import CATEGORY_COLORS, CATEGORY_ICONS
from app.db import fetch_all
from app.models import (
    budget_model,
    goal_model,
    income_model,
    recurring_model,
    transaction_model,
)


def _cur():
    """Return user's active currency symbol (session -> app config -> INR default)."""
    try:
        from flask import current_app, has_app_context, has_request_context, session

        if has_request_context() and session.get("currency_symbol"):
            return session["currency_symbol"]
        return current_app.config.get("CURRENCY_SYMBOL", "₹") if has_app_context() else "₹"
    except Exception:
        return "₹"


def _as_date(value):
    """Normalize a date object or ISO YYYY-MM-DD string to datetime.date."""
    if isinstance(value, date):
        return value
    return date.fromisoformat(str(value)[:10])


def _shift_months(year, month, delta):
    """Shift (year, month) by delta months (positive or negative)."""
    total = (year * 12 + (month - 1)) + delta
    return total // 12, (total % 12) + 1


def _percentile(sorted_vals, pct):
    """Linearly interpolated percentile for a non-empty sorted numeric list."""
    if len(sorted_vals) == 1:
        return float(sorted_vals[0])
    pos = (len(sorted_vals) - 1) * pct
    low = int(math.floor(pos))
    high = min(low + 1, len(sorted_vals) - 1)
    frac = pos - low
    return sorted_vals[low] + (sorted_vals[high] - sorted_vals[low]) * frac


def _health_label(score):
    if score >= 80:
        return "Excellent"
    if score >= 65:
        return "Good"
    if score >= 45:
        return "Fair"
    return "Needs Focus"


def compute_budget_status(user_id, reference_date=None):
    """Return enriched budget status rows for the reference month."""
    today = _as_date(reference_date) if reference_date else date.today()
    budgets = budget_model.list_budgets(user_id)
    if not budgets:
        return []

    days_in_month = calendar.monthrange(today.year, today.month)[1]
    days_elapsed = max(1, min(today.day, days_in_month))
    days_remaining = max(0, days_in_month - today.day)
    allowance_days = max(1, days_in_month - today.day + 1)

    cat_rows = transaction_model.get_category_totals(
        user_id, year=today.year, month=today.month
    )
    spent_by_cat = {
        row["category"]: round(float(row["total"] or 0), 2) for row in cat_rows
    }
    total_month_spent = round(sum(spent_by_cat.values()), 2)

    results = []
    for row in budgets:
        category = row["category"]
        monthly_limit = round(float(row["monthly_limit"] or 0), 2)
        threshold = int(row["alert_threshold"] or 80)
        spent = (
            total_month_spent
            if category == "ALL"
            else round(spent_by_cat.get(category, 0.0), 2)
        )
        remaining = round(monthly_limit - spent, 2)
        percent_used = (
            round((spent / monthly_limit) * 100.0, 1) if monthly_limit > 0 else 0.0
        )

        if spent > monthly_limit:
            status = "exceeded"
        elif percent_used >= threshold:
            status = "warning"
        else:
            status = "healthy"

        projected_spend = round((spent / days_elapsed) * days_in_month, 2)
        daily_safe_allowance = (
            round(remaining / allowance_days, 2) if remaining > 0 else 0.0
        )

        results.append(
            {
                "id": row["id"],
                "category": category,
                "is_overall": category == "ALL",
                "icon": CATEGORY_ICONS.get(category, "bi-wallet2"),
                "color": CATEGORY_COLORS.get(category, "#2563eb"),
                "monthly_limit": monthly_limit,
                "alert_threshold": threshold,
                "spent": spent,
                "remaining": remaining,
                "percent_used": percent_used,
                "progress_width": min(100.0, percent_used),
                "status": status,
                "projected_spend": projected_spend,
                "daily_safe_allowance": daily_safe_allowance,
                "days_remaining": days_remaining,
            }
        )
    return results


def _build_cashflow(user_id, today):
    """Build current-month KPIs and 12-month income/expense/net series."""
    months = [_shift_months(today.year, today.month, offset) for offset in range(-11, 1)]
    years_needed = sorted({y for y, _ in months})

    expense_map = {}
    income_map = {}
    for year in years_needed:
        for row in transaction_model.get_monthly_totals(user_id, year):
            expense_map[(year, int(row["tx_month"]))] = round(
                float(row["total"] or 0), 2
            )
        for row in income_model.get_monthly_income_totals(user_id, year):
            income_map[(year, int(row["inc_month"]))] = round(
                float(row["total"] or 0), 2
            )

    labels = []
    income_series = []
    expense_series = []
    net_series = []

    for year, month in months:
        labels.append(date(year, month, 1).strftime("%b %y"))
        inc_val = round(income_map.get((year, month), 0.0), 2)
        exp_val = round(expense_map.get((year, month), 0.0), 2)
        income_series.append(inc_val)
        expense_series.append(exp_val)
        net_series.append(round(inc_val - exp_val, 2))

    current_income = income_series[-1]
    current_expenses = expense_series[-1]
    net_savings = round(current_income - current_expenses, 2)
    savings_rate = (
        round((net_savings / current_income) * 100.0, 1) if current_income > 0 else 0.0
    )

    return {
        "current_income": current_income,
        "current_expenses": current_expenses,
        "net_savings": net_savings,
        "savings_rate": savings_rate,
        "labels": labels,
        "income": income_series,
        "expenses": expense_series,
        "net": net_series,
    }


def _build_forecast_and_momentum(user_id, today, current_month_spent):
    """Compute blended month-end forecast and category spending momentum."""
    days_in_month = calendar.monthrange(today.year, today.month)[1]
    days_elapsed = max(1, min(today.day, days_in_month))
    linear_projection = round((current_month_spent / days_elapsed) * days_in_month, 2)

    prev_months = [
        _shift_months(today.year, today.month, offset) for offset in (-1, -2, -3)
    ]
    raw_weights = [0.50, 0.30, 0.20]

    prev_totals = []
    prev_cat_sums = defaultdict(float)
    active_cat_months = 0

    for year, month in prev_months:
        cat_rows = transaction_model.get_category_totals(
            user_id, year=year, month=month
        )
        m_total = round(sum(float(r["total"] or 0) for r in cat_rows), 2)
        prev_totals.append(m_total)
        if m_total > 0:
            active_cat_months += 1
        for row in cat_rows:
            prev_cat_sums[row["category"]] += float(row["total"] or 0)

    weighted_sum = 0.0
    weight_norm = 0.0
    for total, weight in zip(prev_totals, raw_weights):
        if total > 0:
            weighted_sum += total * weight
            weight_norm += weight
    weighted_avg_3m = round(weighted_sum / weight_norm, 2) if weight_norm > 0 else 0.0

    if weighted_avg_3m > 0:
        linear_weight = min(0.85, max(0.25, days_elapsed / days_in_month))
        blended_forecast = round(
            linear_projection * linear_weight + weighted_avg_3m * (1.0 - linear_weight),
            2,
        )
        trend_pct = round(
            ((blended_forecast - weighted_avg_3m) / weighted_avg_3m) * 100.0, 1
        )
    else:
        blended_forecast = linear_projection
        trend_pct = 0.0

    forecast = {
        "spend_so_far": round(current_month_spent, 2),
        "days_elapsed": days_elapsed,
        "days_in_month": days_in_month,
        "linear_projection": linear_projection,
        "weighted_avg_3m": weighted_avg_3m,
        "blended_forecast": blended_forecast,
        "trend_pct": trend_pct,
    }

    # Category momentum comparing current month vs trailing 3-month average
    curr_cat_rows = transaction_model.get_category_totals(
        user_id, year=today.year, month=today.month
    )
    curr_cat_map = {
        row["category"]: round(float(row["total"] or 0), 2) for row in curr_cat_rows
    }
    denom = max(1, active_cat_months)
    all_cats = set(curr_cat_map.keys()) | set(prev_cat_sums.keys())
    momentum = []

    for cat in all_cats:
        current = round(curr_cat_map.get(cat, 0.0), 2)
        avg_3m = round(prev_cat_sums.get(cat, 0.0) / denom, 2)
        if avg_3m <= 0:
            if current > 0:
                momentum.append(
                    {
                        "category": cat,
                        "icon": CATEGORY_ICONS.get(cat, "bi-grid"),
                        "color": CATEGORY_COLORS.get(cat, "#64748b"),
                        "current": current,
                        "avg_3m": 0.0,
                        "delta_pct": 100.0,
                        "direction": "up",
                    }
                )
            continue

        delta_pct = round(((current - avg_3m) / avg_3m) * 100.0, 1)
        if abs(delta_pct) >= 15.0 or abs(current - avg_3m) >= 50.0:
            direction = (
                "up" if delta_pct > 0 else ("down" if delta_pct < 0 else "flat")
            )
            momentum.append(
                {
                    "category": cat,
                    "icon": CATEGORY_ICONS.get(cat, "bi-grid"),
                    "color": CATEGORY_COLORS.get(cat, "#64748b"),
                    "current": current,
                    "avg_3m": avg_3m,
                    "delta_pct": delta_pct,
                    "direction": direction,
                }
            )

    momentum.sort(key=lambda item: abs(item["current"] - item["avg_3m"]), reverse=True)
    return forecast, momentum[:6]


def _detect_anomalies(user_id, today):
    """Identify unusually large expenses in the trailing 180 days."""
    cutoff = today - timedelta(days=180)
    rows = fetch_all(
        """
        SELECT id, amount, category, description, transaction_date
        FROM transactions
        WHERE user_id = %s AND transaction_date >= %s AND transaction_date <= %s
        ORDER BY transaction_date DESC, id DESC
        """,
        (user_id, cutoff, today),
    )
    if not rows:
        return []

    by_category = defaultdict(list)
    all_amounts = []
    for row in rows:
        amt = float(row["amount"] or 0)
        by_category[row["category"]].append(amt)
        all_amounts.append(amt)

    cat_stats = {}
    for cat, amounts in by_category.items():
        if len(amounts) >= 3:
            mean = sum(amounts) / len(amounts)
            variance = sum((x - mean) ** 2 for x in amounts) / len(amounts)
            stddev = math.sqrt(variance)
            iqr_fence = None
            if len(amounts) >= 4:
                sorted_amts = sorted(amounts)
                q1 = _percentile(sorted_amts, 0.25)
                q3 = _percentile(sorted_amts, 0.75)
                iqr = q3 - q1
                if iqr > 0:
                    iqr_fence = q3 + 1.5 * iqr
            cat_stats[cat] = (mean, stddev, iqr_fence)

    overall_stats = None
    if not cat_stats and len(all_amounts) >= 5:
        mean = sum(all_amounts) / len(all_amounts)
        variance = sum((x - mean) ** 2 for x in all_amounts) / len(all_amounts)
        overall_stats = (mean, math.sqrt(variance), None)

    anomalies = []
    for row in rows:
        amt = float(row["amount"] or 0)
        cat = row["category"]
        stats = cat_stats.get(cat) or overall_stats
        if not stats:
            continue
        mean, stddev, iqr_fence = stats
        if stddev <= 0:
            continue
        z_score = (amt - mean) / stddev
        is_z_outlier = z_score >= 1.8
        is_iqr_outlier = iqr_fence is not None and amt > iqr_fence and z_score >= 1.4
        if not (is_z_outlier or is_iqr_outlier):
            continue

        scope_label = cat if cat in cat_stats else "overall"
        ratio = round(amt / mean, 1) if mean > 0 else 0.0
        reason = (
            f"{ratio}x your {scope_label} average of {_cur()}{mean:,.2f} "
            f"(z-score {z_score:.1f})."
        )
        tx_date = _as_date(row["transaction_date"])
        anomalies.append(
            {
                "id": row["id"],
                "description": row["description"],
                "category": cat,
                "amount": round(amt, 2),
                "transaction_date": tx_date.isoformat(),
                "z_score": round(z_score, 2),
                "category_avg": round(mean, 2),
                "reason": reason,
            }
        )

    anomalies.sort(key=lambda item: item["z_score"], reverse=True)
    return anomalies[:8]


def _compute_health_score(cashflow, budgets, goals):
    """Calculate a composite 0-100 financial health score and breakdown."""
    # 1. Savings rate score (0-100)
    if cashflow["current_income"] > 0:
        sr = cashflow["savings_rate"]
        if sr >= 30:
            savings_score = 100
        elif sr >= 0:
            savings_score = int(round(45 + (sr / 30.0) * 55))
        else:
            savings_score = int(max(10, round(45 + sr * 0.7)))
    else:
        savings_score = 50

    # 2. Budget adherence score (0-100)
    if budgets:
        b_scores = []
        for b in budgets:
            if b["status"] == "healthy":
                b_scores.append(100)
            elif b["status"] == "warning":
                b_scores.append(70)
            else:
                overage = max(0.0, b["percent_used"] - 100.0)
                b_scores.append(max(10, 100 - overage * 2.0))
        budget_score = int(round(sum(b_scores) / len(b_scores)))
    else:
        budget_score = 50

    # 3. Spending consistency score (0-100) across active historical months
    active_expenses = [val for val in cashflow["expenses"][:-1] if val > 0][-6:]
    if len(active_expenses) >= 2:
        mean = sum(active_expenses) / len(active_expenses)
        variance = sum((x - mean) ** 2 for x in active_expenses) / len(active_expenses)
        cv = math.sqrt(variance) / mean if mean > 0 else 0.0
        consistency_score = int(max(15, min(100, round(100 - cv * 85))))
    else:
        consistency_score = 60

    # 4. Goal progress score (0-100)
    if goals:
        g_pcts = []
        for g in goals:
            target = float(g["target_amount"] or 0)
            current = float(g["current_amount"] or 0)
            pct = min(100.0, (current / target) * 100.0) if target > 0 else 0.0
            g_pcts.append(pct)
        goal_score = int(round(sum(g_pcts) / len(g_pcts)))
    else:
        goal_score = 50

    composite = int(
        round(
            savings_score * 0.35
            + budget_score * 0.25
            + consistency_score * 0.20
            + goal_score * 0.20
        )
    )
    composite = max(0, min(100, composite))

    return {
        "score": composite,
        "label": _health_label(composite),
        "components": {
            "savings_rate": savings_score,
            "budget_adherence": budget_score,
            "consistency": consistency_score,
            "goal_progress": goal_score,
        },
    }


def _build_upcoming_bills(user_id, today):
    """Return active recurring bills due within the next 14 days (or overdue)."""
    cutoff = today + timedelta(days=14)
    rows = recurring_model.get_due_recurring(user_id, up_to_date=cutoff)
    bills = []
    for row in rows:
        due = _as_date(row["next_due_date"])
        days_until = (due - today).days
        bills.append(
            {
                "id": row["id"],
                "description": row["description"],
                "category": row["category"],
                "amount": round(float(row["amount"] or 0), 2),
                "frequency": row["frequency"],
                "next_due_date": due.isoformat(),
                "days_until_due": days_until,
                "is_overdue": days_until < 0,
            }
        )
    return bills


def _build_recommendations(
    budgets, cashflow, forecast, anomalies, momentum, upcoming_bills, goals
):
    """Generate 3-5 concrete, data-driven financial recommendations."""
    tips = []

    exceeded = [b for b in budgets if b["status"] == "exceeded"]
    warning = [b for b in budgets if b["status"] == "warning"]
    if exceeded:
        worst = max(exceeded, key=lambda b: b["percent_used"])
        label = "Overall budget" if worst["is_overall"] else f"{worst['category']} budget"
        over_amt = abs(worst["remaining"])
        tips.append(
            {
                "title": f"{label} exceeded by {_cur()}{over_amt:,.2f}",
                "message": (
                    f"You have used {worst['percent_used']:.1f}% of your "
                    f"{_cur()}{worst['monthly_limit']:,.2f} monthly cap. Pause discretionary "
                    f"spend in this area for the rest of the month."
                ),
                "severity": "danger",
                "icon": "bi-exclamation-triangle",
            }
        )
    elif warning:
        watch = max(warning, key=lambda b: b["percent_used"])
        label = "Overall budget" if watch["is_overall"] else f"{watch['category']} budget"
        tips.append(
            {
                "title": f"{label} nearing limit ({watch['percent_used']:.0f}%)",
                "message": (
                    f"You have {_cur()}{watch['remaining']:,.2f} left. Keep spending under "
                    f"{_cur()}{watch['daily_safe_allowance']:,.2f}/day to stay within cap."
                ),
                "severity": "warning",
                "icon": "bi-speedometer2",
            }
        )

    if cashflow["current_income"] > 0:
        sr = cashflow["savings_rate"]
        if sr < 15.0:
            target_save = round(cashflow["current_income"] * 0.20, 2)
            gap = max(0.0, round(target_save - cashflow["net_savings"], 2))
            tips.append(
                {
                    "title": f"Boost savings rate from {sr:.1f}% toward 20%",
                    "message": (
                        f"Saving an extra {_cur()}{gap:,.2f} this month would reach a 20% "
                        f"savings rate ({_cur()}{target_save:,.2f} on "
                        f"{_cur()}{cashflow['current_income']:,.2f} income)."
                    ),
                    "severity": "warning",
                    "icon": "bi-piggy-bank",
                }
            )
        else:
            tips.append(
                {
                    "title": f"Strong {sr:.1f}% savings rate this month",
                    "message": (
                        f"You are on track to retain {_cur()}{cashflow['net_savings']:,.2f} "
                        f"net cashflow. Consider allocating a portion toward an active goal."
                    ),
                    "severity": "success",
                    "icon": "bi-graph-up-arrow",
                }
            )

    if forecast["weighted_avg_3m"] > 0 and forecast["trend_pct"] >= 10.0:
        delta = forecast["blended_forecast"] - forecast["weighted_avg_3m"]
        tips.append(
            {
                "title": f"Projected spend is {forecast['trend_pct']:.1f}% above norm",
                "message": (
                    f"Your blended month-end forecast is "
                    f"{_cur()}{forecast['blended_forecast']:,.2f} versus a 3-month weighted "
                    f"average of {_cur()}{forecast['weighted_avg_3m']:,.2f} (+{_cur()}{delta:,.2f})."
                ),
                "severity": "warning",
                "icon": "bi-activity",
            }
        )

    if upcoming_bills:
        total_due = sum(b["amount"] for b in upcoming_bills)
        overdue_count = sum(1 for b in upcoming_bills if b["is_overdue"])
        prefix = f"{overdue_count} overdue and " if overdue_count else ""
        tips.append(
            {
                "title": f"{_cur()}{total_due:,.2f} in upcoming recurring bills",
                "message": (
                    f"You have {prefix}{len(upcoming_bills)} active recurring bill(s) "
                    f"due within 14 days. Reserve funds so cashflow stays predictable."
                ),
                "severity": "danger" if overdue_count else "info",
                "icon": "bi-calendar-event",
            }
        )

    if anomalies:
        top = anomalies[0]
        tips.append(
            {
                "title": f"Review unusual {_cur()}{top['amount']:,.2f} {top['category']} charge",
                "message": (
                    f"'{top['description']}' on {top['transaction_date']} is higher "
                    f"than your typical {_cur()}{top['category_avg']:,.2f} average."
                ),
                "severity": "warning",
                "icon": "bi-search",
            }
        )

    rising = [m for m in momentum if m["direction"] == "up" and m["avg_3m"] > 0]
    if rising and len(tips) < 5:
        top_up = rising[0]
        tips.append(
            {
                "title": f"{top_up['category']} spending is up {top_up['delta_pct']:.0f}%",
                "message": (
                    f"Current spend is {_cur()}{top_up['current']:,.2f} compared to your "
                    f"{_cur()}{top_up['avg_3m']:,.2f} 3-month average."
                ),
                "severity": "info",
                "icon": "bi-arrow-up-right-circle",
            }
        )

    # Helpful onboarding/baseline tips to guarantee 3-5 actionable items
    if not budgets and len(tips) < 3:
        tips.append(
            {
                "title": "Set monthly budgets for key categories",
                "message": (
                    "Adding even an overall monthly spending cap unlocks daily safe "
                    "allowance tracking and proactive overspend alerts."
                ),
                "severity": "info",
                "icon": "bi-sliders",
            }
        )
    if cashflow["current_income"] <= 0 and len(tips) < 3:
        tips.append(
            {
                "title": "Log your monthly income sources",
                "message": (
                    "Recording salary or freelance inflows unlocks net cashflow "
                    "tracking and accurate savings-rate scoring."
                ),
                "severity": "info",
                "icon": "bi-cash-coin",
            }
        )
    if not goals and len(tips) < 3:
        tips.append(
            {
                "title": "Create a savings goal to track momentum",
                "message": (
                    "Set a target amount and date for an emergency fund, trip, or "
                    "major purchase to factor goal progress into your health score."
                ),
                "severity": "info",
                "icon": "bi-bullseye",
            }
        )

    return tips[:5]


def compute_intelligence(user_id, reference_date=None):
    """Compute the full financial intelligence payload for user_id."""
    today = _as_date(reference_date) if reference_date else date.today()
    budgets = compute_budget_status(user_id, reference_date=today)
    cashflow = _build_cashflow(user_id, today)
    forecast, category_momentum = _build_forecast_and_momentum(
        user_id, today, cashflow["current_expenses"]
    )
    anomalies = _detect_anomalies(user_id, today)
    goals = goal_model.list_goals(user_id)
    upcoming_bills = _build_upcoming_bills(user_id, today)
    health_score = _compute_health_score(cashflow, budgets, goals)
    recommendations = _build_recommendations(
        budgets, cashflow, forecast, anomalies, category_momentum, upcoming_bills, goals
    )

    return {
        "as_of": today.isoformat(),
        "health_score": health_score,
        "cashflow": cashflow,
        "forecast": forecast,
        "anomalies": anomalies,
        "category_momentum": category_momentum,
        "recommendations": recommendations,
        "upcoming_bills": upcoming_bills,
        "budgets": budgets,
    }
