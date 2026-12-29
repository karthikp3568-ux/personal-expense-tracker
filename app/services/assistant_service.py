"""Deterministic, SQL-backed personal finance assistant (zero external APIs).

Answers natural-language spending, budget, upcoming-payment, savings-rate,
financial health score, and goal-progress questions directly from the
authenticated user's live MySQL/SQLite records. Sentences that describe money
spent, lent, or borrowed are saved through voice_entry_service.
"""

import calendar
import re
from datetime import date, timedelta
from app.constants import CATEGORIES
from app.db import fetch_all
from app.models import (
    goal_model,
    income_model,
    recurring_model,
    transaction_model,
)
from app.services import intelligence_service, lend_service, voice_entry_service

QUICK_QUESTIONS = [
    "How much did I spend this month?",
    "What is my highest expense category?",
    "Compare this month with last month",
    "How much budget remains?",
    "What are my upcoming payments?",
    "How much have I saved this year?",
    "What is my financial health score?",
    "How are my savings goals doing?",
    "Who owes me money?",
]

# Ordered so longer/more-specific phrases match before shorter ones.
CATEGORY_ALIASES = [
    ("bills and taxes", "Bills and Taxes"),
    ("bills & taxes", "Bills and Taxes"),
    ("transportation", "Transportation"),
    ("miscellaneous", "Miscellaneous"),
    ("groceries", "Groceries"),
    ("household", "Household"),
    ("vacations", "Vacations"),
    ("vacation", "Vacations"),
    ("clothing", "Clothing"),
    ("clothes", "Clothing"),
    ("apparel", "Clothing"),
    ("grocery", "Groceries"),
    ("supermarket", "Groceries"),
    ("transport", "Transportation"),
    ("commute", "Transportation"),
    ("travel", "Vacations"),
    ("taxes", "Bills and Taxes"),
    ("utilities", "Bills and Taxes"),
    ("bills", "Bills and Taxes"),
    ("bill", "Bills and Taxes"),
    ("dining", "Food"),
    ("restaurant", "Food"),
    ("coffee", "Food"),
    ("food", "Food"),
    ("home", "Household"),
    ("rent", "Rent"),
    ("misc", "Miscellaneous"),
]


def _as_date(value):
    """Normalize a date object or ISO YYYY-MM-DD string to datetime.date."""
    if isinstance(value, date):
        return value
    return date.fromisoformat(str(value)[:10])


def _shift_months(year, month, delta):
    """Shift (year, month) by delta months."""
    total = (year * 12 + (month - 1)) + delta
    return total // 12, (total % 12) + 1


def _fmt(amount, currency_symbol="₹"):
    """Format a numeric value with currency symbol and thousands separators."""
    try:
        val = float(amount or 0)
    except (TypeError, ValueError):
        val = 0.0
    if val < 0:
        return f"-{currency_symbol}{abs(val):,.2f}"
    return f"{currency_symbol}{val:,.2f}"


def _extract_total(row, key="total"):
    """Safely extract a rounded float aggregate from a dict row."""
    if isinstance(row, dict):
        return round(float(row.get(key) or 0), 2)
    return round(float(row or 0), 2)


def _match_category(text):
    """Match any of the 9 expense categories or common aliases in text."""
    for cat in CATEGORIES:
        if re.search(rf"\b{re.escape(cat.lower())}\b", text):
            return cat
    for alias, canonical in CATEGORY_ALIASES:
        if re.search(rf"\b{re.escape(alias)}\b", text):
            return canonical
    return None


def _get_upcoming_subscriptions(user_id, today, cutoff):
    """Return active subscriptions due on or before cutoff if table exists."""
    try:
        rows = fetch_all(
            """
            SELECT id, name, category, price, billing_cycle, renewal_date, status
            FROM subscriptions
            WHERE user_id = %s
              AND status = 'active'
              AND renewal_date <= %s
            ORDER BY renewal_date ASC, id ASC
            """,
            (user_id, cutoff),
        )
    except Exception:
        return []

    items = []
    for row in rows:
        due = _as_date(row["renewal_date"])
        days_until = (due - today).days
        items.append(
            {
                "kind": "subscription",
                "name": row["name"],
                "category": row.get("category") or "Bills and Taxes",
                "amount": round(float(row.get("price") or 0), 2),
                "frequency": row.get("billing_cycle") or "monthly",
                "due_date": due.isoformat(),
                "days_until_due": days_until,
                "is_overdue": days_until < 0,
            }
        )
    return items


def _handle_month_spend(user_id, today, cur, use_last_month=False):
    target_year, target_month = (
        _shift_months(today.year, today.month, -1)
        if use_last_month
        else (today.year, today.month)
    )
    label = f"{calendar.month_name[target_month]} {target_year}"
    stats = transaction_model.get_period_total(user_id, target_year, target_month)
    total = _extract_total(stats, "total")
    tx_count = int(stats.get("tx_count", 0)) if isinstance(stats, dict) else 0
    avg = round(total / tx_count, 2) if tx_count > 0 else 0.0

    if tx_count == 0:
        answer = (
            f"You have not recorded any expenses for {label} yet "
            f"(total: {_fmt(0, cur)})."
        )
    else:
        answer = (
            f"In {label}, you spent {_fmt(total, cur)} across {tx_count} "
            f"transaction{'s' if tx_count != 1 else ''} "
            f"(average {_fmt(avg, cur)} per transaction)."
        )

    return {
        "answer": answer,
        "intent": "last_month_spend" if use_last_month else "month_spend",
        "data": {
            "period": label,
            "year": target_year,
            "month": target_month,
            "total": total,
            "tx_count": tx_count,
            "average": avg,
        },
        "suggestions": [
            "What is my highest expense category?",
            "Compare this month with last month",
            "How much budget remains?",
        ],
    }


def _handle_highest_category(user_id, today, cur, text):
    if "last month" in text:
        year, month = _shift_months(today.year, today.month, -1)
        period_label = f"{calendar.month_name[month]} {year}"
    elif "this year" in text or "year" in text:
        year, month = today.year, None
        period_label = str(today.year)
    else:
        year, month = today.year, today.month
        period_label = f"{calendar.month_name[month]} {year}"

    rows = transaction_model.get_category_totals(user_id, year=year, month=month)
    if not rows:
        return {
            "answer": f"No expenses recorded for {period_label} yet, so there is no top category.",
            "intent": "highest_category",
            "data": {"period": period_label, "top_category": None, "categories": []},
            "suggestions": [
                "How much did I spend this month?",
                "How much have I saved this year?",
                "What are my upcoming payments?",
            ],
        }

    total_all = sum(float(r.get("total") or 0) for r in rows)
    top = rows[0]
    top_cat = top["category"]
    top_total = round(float(top.get("total") or 0), 2)
    top_count = int(top.get("tx_count") or 0)
    share = round((top_total / total_all) * 100.0, 1) if total_all > 0 else 0.0

    answer = (
        f"Your highest expense category for {period_label} is {top_cat} at "
        f"{_fmt(top_total, cur)} ({share:.1f}% of your {_fmt(total_all, cur)} total "
        f"across {top_count} transaction{'s' if top_count != 1 else ''})."
    )
    if len(rows) > 1:
        runner_up = rows[1]
        answer += (
            f" Runner-up: {runner_up['category']} "
            f"({_fmt(runner_up.get('total') or 0, cur)})."
        )

    return {
        "answer": answer,
        "intent": "highest_category",
        "data": {
            "period": period_label,
            "top_category": top_cat,
            "top_amount": top_total,
            "share_pct": share,
            "total": round(total_all, 2),
            "categories": [
                {
                    "category": r["category"],
                    "total": round(float(r.get("total") or 0), 2),
                    "tx_count": int(r.get("tx_count") or 0),
                }
                for r in rows[:5]
            ],
        },
        "suggestions": [
            f"How much did I spend on {top_cat}?",
            "Compare this month with last month",
            "How much budget remains?",
        ],
    }


def _handle_category_spend(user_id, today, cur, category, text):
    if "last month" in text:
        year, month = _shift_months(today.year, today.month, -1)
        period_label = f"{calendar.month_name[month]} {year}"
    elif "this year" in text or "yearly" in text or "year" in text:
        year, month = today.year, None
        period_label = str(today.year)
    elif "all time" in text or "ever" in text or "total overall" in text:
        year, month = None, None
        period_label = "all time"
    else:
        year, month = today.year, today.month
        period_label = f"{calendar.month_name[month]} {year}"

    summary = transaction_model.summarize_filtered_transactions(
        user_id, month=month, year=year, category=category
    )
    total = _extract_total(summary, "total_amount")
    tx_count = int(summary.get("tx_count", 0)) if isinstance(summary, dict) else 0

    if tx_count == 0:
        answer = (
            f"You spent {_fmt(0, cur)} on {category} in {period_label} "
            "(no transactions found)."
        )
    else:
        answer = (
            f"You spent {_fmt(total, cur)} on {category} in {period_label} "
            f"across {tx_count} transaction{'s' if tx_count != 1 else ''}."
        )

    other_cat = "Food" if category != "Food" else "Groceries"
    return {
        "answer": answer,
        "intent": "category_spend",
        "data": {
            "category": category,
            "period": period_label,
            "total": total,
            "tx_count": tx_count,
        },
        "suggestions": [
            f"How much did I spend on {other_cat}?",
            "What is my highest expense category?",
            "How much budget remains?",
        ],
    }


def _handle_compare_months(user_id, today, cur):
    curr_year, curr_month = today.year, today.month
    prev_year, prev_month = _shift_months(curr_year, curr_month, -1)

    curr_label = f"{calendar.month_name[curr_month]} {curr_year}"
    prev_label = f"{calendar.month_name[prev_month]} {prev_year}"

    curr_stats = transaction_model.get_period_total(user_id, curr_year, curr_month)
    prev_stats = transaction_model.get_period_total(user_id, prev_year, prev_month)
    curr_total = _extract_total(curr_stats, "total")
    prev_total = _extract_total(prev_stats, "total")
    diff = round(curr_total - prev_total, 2)

    if prev_total > 0:
        pct_change = round((diff / prev_total) * 100.0, 1)
        direction = "more" if diff > 0 else ("less" if diff < 0 else "the same")
        if diff == 0:
            answer = (
                f"Your spending in {curr_label} ({_fmt(curr_total, cur)}) matches "
                f"{prev_label} ({_fmt(prev_total, cur)}) exactly."
            )
        else:
            answer = (
                f"In {curr_label} you spent {_fmt(curr_total, cur)}, compared to "
                f"{_fmt(prev_total, cur)} in {prev_label}. That is "
                f"{_fmt(abs(diff), cur)} ({abs(pct_change):.1f}%) {direction} than last month."
            )
    else:
        pct_change = None
        if curr_total > 0:
            answer = (
                f"In {curr_label} you spent {_fmt(curr_total, cur)}. "
                f"There were no recorded expenses in {prev_label} to compare against."
            )
        else:
            answer = (
                f"No expenses have been recorded in either {curr_label} or {prev_label}."
            )

    return {
        "answer": answer,
        "intent": "compare_months",
        "data": {
            "current_period": curr_label,
            "current_total": curr_total,
            "previous_period": prev_label,
            "previous_total": prev_total,
            "difference": diff,
            "pct_change": pct_change,
        },
        "suggestions": [
            "What is my highest expense category?",
            "How much budget remains?",
            "What is my financial health score?",
        ],
    }


def _handle_budget_remaining(user_id, today, cur):
    budgets = intelligence_service.compute_budget_status(user_id, reference_date=today)
    if not budgets:
        return {
            "answer": (
                "You haven't configured any monthly budgets yet. "
                "Head to Smart Budgets to set an overall or category limit."
            ),
            "intent": "budget_remaining",
            "data": {"has_budgets": False, "budgets": []},
            "suggestions": [
                "How much did I spend this month?",
                "What is my highest expense category?",
                "How are my savings goals doing?",
            ],
        }

    overall = next((b for b in budgets if b["is_overall"]), None)
    if overall:
        rem = overall["remaining"]
        if rem >= 0:
            answer = (
                f"Your overall monthly budget has {_fmt(rem, cur)} remaining "
                f"({overall['percent_used']:.1f}% used: {_fmt(overall['spent'], cur)} of "
                f"{_fmt(overall['monthly_limit'], cur)}). Safe daily pace: "
                f"{_fmt(overall['daily_safe_allowance'], cur)}/day."
            )
        else:
            answer = (
                f"You have exceeded your overall monthly budget by {_fmt(abs(rem), cur)} "
                f"({overall['percent_used']:.1f}% used: {_fmt(overall['spent'], cur)} of "
                f"{_fmt(overall['monthly_limit'], cur)})."
            )
        other_alerts = [
            b for b in budgets if not b["is_overall"] and b["status"] in ("warning", "exceeded")
        ]
        if other_alerts:
            names = ", ".join(
                f"{b['category']} ({b['percent_used']:.0f}%)" for b in other_alerts[:3]
            )
            answer += f" Watchlist categories: {names}."
    else:
        total_limit = round(sum(b["monthly_limit"] for b in budgets), 2)
        total_spent = round(sum(b["spent"] for b in budgets), 2)
        total_rem = round(total_limit - total_spent, 2)
        lines = [
            f"{b['category']}: {_fmt(b['remaining'], cur)} left ({b['percent_used']:.0f}% used)"
            for b in budgets[:4]
        ]
        answer = (
            f"Across {len(budgets)} category budget(s), you have {_fmt(total_rem, cur)} "
            f"remaining ({_fmt(total_spent, cur)} of {_fmt(total_limit, cur)} spent). "
            + "; ".join(lines)
            + "."
        )

    return {
        "answer": answer,
        "intent": "budget_remaining",
        "data": {
            "has_budgets": True,
            "overall": overall,
            "budgets": [
                {
                    "category": b["category"],
                    "monthly_limit": b["monthly_limit"],
                    "spent": b["spent"],
                    "remaining": b["remaining"],
                    "percent_used": b["percent_used"],
                    "status": b["status"],
                }
                for b in budgets
            ],
        },
        "suggestions": [
            "How much did I spend this month?",
            "What are my upcoming payments?",
            "What is my financial health score?",
        ],
    }


def _handle_upcoming_payments(user_id, today, cur):
    cutoff = today + timedelta(days=14)
    recurring_rows = recurring_model.get_due_recurring(user_id, up_to_date=cutoff)
    items = []
    for row in recurring_rows:
        due = _as_date(row["next_due_date"])
        days_until = (due - today).days
        items.append(
            {
                "kind": "recurring",
                "name": row["description"],
                "category": row["category"],
                "amount": round(float(row.get("amount") or 0), 2),
                "frequency": row["frequency"],
                "due_date": due.isoformat(),
                "days_until_due": days_until,
                "is_overdue": days_until < 0,
            }
        )

    items.extend(_get_upcoming_subscriptions(user_id, today, cutoff))
    items.sort(key=lambda i: (i["due_date"], i["name"].lower()))

    if not items:
        return {
            "answer": (
                "You have no active recurring bills or subscriptions due in the next 14 days."
            ),
            "intent": "upcoming_payments",
            "data": {"count": 0, "total_due": 0.0, "payments": []},
            "suggestions": [
                "How much budget remains?",
                "How much have I saved this year?",
                "How are my savings goals doing?",
            ],
        }

    total_due = round(sum(i["amount"] for i in items), 2)
    overdue_count = sum(1 for i in items if i["is_overdue"])
    preview = []
    for item in items[:5]:
        tag = "Sub" if item["kind"] == "subscription" else "Bill"
        when = (
            f"overdue ({item['due_date']})"
            if item["is_overdue"]
            else f"due {item['due_date']}"
        )
        preview.append(f"{item['name']} [{tag}]: {_fmt(item['amount'], cur)} ({when})")

    prefix = f" ({overdue_count} overdue)" if overdue_count else ""
    answer = (
        f"You have {len(items)} upcoming payment{'s' if len(items) != 1 else ''}{prefix} "
        f"totaling {_fmt(total_due, cur)} due within 14 days: "
        + "; ".join(preview)
        + "."
    )
    if len(items) > 5:
        answer += f" Plus {len(items) - 5} more."

    return {
        "answer": answer,
        "intent": "upcoming_payments",
        "data": {
            "count": len(items),
            "overdue_count": overdue_count,
            "total_due": total_due,
            "window_days": 14,
            "payments": items,
        },
        "suggestions": [
            "How much budget remains?",
            "How much did I spend this month?",
            "What is my financial health score?",
        ],
    }


def _handle_year_savings(user_id, today, cur):
    year = today.year
    inc_stats = income_model.get_period_income_total(user_id, year)
    exp_stats = transaction_model.get_period_total(user_id, year)
    year_income = _extract_total(inc_stats, "total")
    year_expenses = _extract_total(exp_stats, "total")
    net_saved = round(year_income - year_expenses, 2)
    savings_rate = (
        round((net_saved / year_income) * 100.0, 1) if year_income > 0 else 0.0
    )

    if year_income == 0 and year_expenses == 0:
        answer = (
            f"No income or expense entries have been recorded in {year} yet. "
            "Log your income and expenses to track yearly savings."
        )
    elif year_income == 0:
        answer = (
            f"In {year}, you have spent {_fmt(year_expenses, cur)} and recorded "
            f"{_fmt(0, cur)} in income (net: {_fmt(net_saved, cur)}). "
            "Add income entries to calculate your savings rate."
        )
    elif net_saved >= 0:
        answer = (
            f"So far in {year}, you have saved {_fmt(net_saved, cur)} "
            f"({_fmt(year_income, cur)} income minus {_fmt(year_expenses, cur)} expenses), "
            f"a savings rate of {savings_rate:.1f}%."
        )
    else:
        answer = (
            f"So far in {year}, your expenses ({_fmt(year_expenses, cur)}) exceed "
            f"your income ({_fmt(year_income, cur)}) by {_fmt(abs(net_saved), cur)} "
            f"(savings rate: {savings_rate:.1f}%)."
        )

    return {
        "answer": answer,
        "intent": "year_savings",
        "data": {
            "year": year,
            "income": year_income,
            "expenses": year_expenses,
            "net_saved": net_saved,
            "savings_rate": savings_rate,
        },
        "suggestions": [
            "How are my savings goals doing?",
            "What is my financial health score?",
            "Compare this month with last month",
        ],
    }


def _handle_health_score(user_id, today):
    intel = intelligence_service.compute_intelligence(user_id, reference_date=today)
    hs = intel["health_score"]
    comps = hs["components"]
    answer = (
        f"Your financial health score is {hs['score']}/100 ({hs['label']}). "
        f"Breakdown — Savings Rate: {comps['savings_rate']}/100, "
        f"Budget Adherence: {comps['budget_adherence']}/100, "
        f"Consistency: {comps['consistency']}/100, "
        f"Goal Progress: {comps['goal_progress']}/100."
    )
    return {
        "answer": answer,
        "intent": "health_score",
        "data": hs,
        "suggestions": [
            "How much budget remains?",
            "How much have I saved this year?",
            "How are my savings goals doing?",
        ],
    }


def _handle_savings_goals(user_id, cur):
    goals = goal_model.list_goals(user_id)
    if not goals:
        return {
            "answer": (
                "You don't have any savings goals yet. "
                "Create a goal in Savings Goals to track your milestones."
            ),
            "intent": "savings_goals",
            "data": {"count": 0, "goals": []},
            "suggestions": [
                "How much have I saved this year?",
                "What is my financial health score?",
                "How much budget remains?",
            ],
        }

    enriched = []
    total_saved = 0.0
    total_target = 0.0
    completed = 0
    for g in goals:
        target = round(float(g.get("target_amount") or 0), 2)
        current = round(float(g.get("current_amount") or 0), 2)
        pct = round((current / target) * 100.0, 1) if target > 0 else 0.0
        remaining = max(0.0, round(target - current, 2))
        if current >= target and target > 0:
            completed += 1
        total_saved += current
        total_target += target
        enriched.append(
            {
                "id": g["id"],
                "title": g["title"],
                "current_amount": current,
                "target_amount": target,
                "remaining": remaining,
                "percent": min(100.0, pct),
                "target_date": _as_date(g["target_date"]).isoformat(),
            }
        )

    overall_pct = round((total_saved / total_target) * 100.0, 1) if total_target > 0 else 0.0
    summary_parts = [
        f"{g['title']}: {g['percent']:.0f}% ({_fmt(g['current_amount'], cur)} / {_fmt(g['target_amount'], cur)})"
        for g in enriched[:4]
    ]
    answer = (
        f"You have {len(goals)} savings goal{'s' if len(goals) != 1 else ''} "
        f"({completed} completed) at {overall_pct:.1f}% overall progress "
        f"({_fmt(total_saved, cur)} of {_fmt(total_target, cur)}). "
        + "; ".join(summary_parts)
        + "."
    )

    return {
        "answer": answer,
        "intent": "savings_goals",
        "data": {
            "count": len(goals),
            "completed": completed,
            "total_saved": round(total_saved, 2),
            "total_target": round(total_target, 2),
            "overall_percent": overall_pct,
            "goals": enriched,
        },
        "suggestions": [
            "How much have I saved this year?",
            "What is my financial health score?",
            "What are my upcoming payments?",
        ],
    }


def _handle_lend_borrow(user_id, cur, text):
    """Say who owes the user and whom the user owes."""

    def money(value):
        return _fmt(value, cur)

    people = lend_service.get_people(user_id)
    named = [p for p in people if re.search(rf"(?<!\w){re.escape(p['key'])}(?!\w)", text)]
    open_people = named or [p for p in people if p["balance"] != 0]
    if not open_people:
        answer = "Nothing is pending. Nobody owes you money and you owe nobody."
    else:
        answer = "\n".join(voice_entry_service.balance_text(p, money) for p in open_people)
    totals = lend_service.get_totals(people)
    return {
        "answer": answer,
        "intent": "lend_borrow",
        "data": {
            "to_get": float(totals["to_get"]),
            "to_give": float(totals["to_give"]),
            "people": [
                {"name": p["name"], "balance": float(p["balance"])} for p in open_people
            ],
        },
        "suggestions": voice_entry_service.SAFE_SUGGESTIONS,
    }


def _fallback_response():
    return {
        "answer": (
            "I couldn't understand that yet. To add something, say it like "
            "\"I spent 200 on lunch\" or \"I lent Kiran 100\". You can also ask:\n"
            "• How much did I spend this month?\n"
            "• What is my highest expense category?\n"
            "• How much did I spend on Food? (works for all 9 categories)\n"
            "• Compare this month with last month\n"
            "• How much budget remains?\n"
            "• What are my upcoming payments?\n"
            "• How much have I saved this year?\n"
            "• What is my financial health score?\n"
            "• How are my savings goals doing?"
        ),
        "intent": "fallback",
        "data": {"supported_questions": QUICK_QUESTIONS},
        "suggestions": QUICK_QUESTIONS[:4],
    }


def answer_question(user_id, question, currency_symbol="₹", reference_date=None):
    """Route a natural-language finance question to the matching SQL-backed handler."""
    today = _as_date(reference_date) if reference_date else date.today()
    raw_q = str(question or "").strip()
    if not raw_q:
        return _fallback_response()

    text = re.sub(r"\s+", " ", raw_q.lower()).strip()

    # 0. Sentences that add an entry ("I spent 200 on lunch", "I lent Kiran 100")
    added = voice_entry_service.handle(
        user_id, raw_q, today, lambda value: _fmt(value, currency_symbol)
    )
    if added:
        return added
    if re.search(r"\b(?:owes?|owed|lent|lend|borrow|borrowed)\b", text):
        return _handle_lend_borrow(user_id, currency_symbol, text)

    # 1. Compare this month vs last month
    if (
        "compare" in text
        or "vs last month" in text
        or "versus last month" in text
        or "month over month" in text
        or "compared to last month" in text
    ):
        return _handle_compare_months(user_id, today, currency_symbol)

    # 2. Financial health score
    if (
        "health score" in text
        or "financial health" in text
        or "financial score" in text
        or "how healthy" in text
        or ("health" in text and "score" in text)
    ):
        return _handle_health_score(user_id, today)

    # 3. Savings goals
    if "goal" in text or "goals" in text:
        return _handle_savings_goals(user_id, currency_symbol)

    # 4. Budget remaining / status
    if "budget" in text:
        return _handle_budget_remaining(user_id, today, currency_symbol)

    # 5. Upcoming payments / bills / subscriptions
    if (
        "upcoming" in text
        or "due" in text
        or "subscription" in text
        or "recurring" in text
        or "next payment" in text
        or "scheduled bill" in text
    ):
        return _handle_upcoming_payments(user_id, today, currency_symbol)

    # 6. Yearly savings
    if (
        ("saved" in text or "saving" in text or "savings" in text)
        and ("year" in text or "ytd" in text or "annual" in text or "this year" in text)
    ) or text.strip("?!") in ("how much have i saved", "my savings"):
        return _handle_year_savings(user_id, today, currency_symbol)

    # 7. Highest / top expense category
    if (
        ("highest" in text or "top" in text or "biggest" in text or "largest" in text or "most" in text)
        and ("category" in text or "expense" in text or "spend" in text or "spent" in text)
    ):
        return _handle_highest_category(user_id, today, currency_symbol, text)

    # 8. Spend on a specific category (supports all 9 categories)
    matched_cat = _match_category(text)
    if matched_cat and any(
        kw in text
        for kw in ("spend", "spent", "spending", "cost", "total", "paid", "how much")
    ):
        return _handle_category_spend(user_id, today, currency_symbol, matched_cat, text)

    # 9. Total spend this year / this month / last month
    if any(kw in text for kw in ("spend", "spent", "spending", "expense", "expenses")):
        if "this year" in text or "ytd" in text or "year to date" in text or "annual" in text:
            stats = transaction_model.get_period_total(user_id, today.year)
            total = float(stats["total"] or 0.0)
            count = int(stats["tx_count"] or 0)
            return {
                "answer": (
                    f"You have spent {_fmt(total, currency_symbol)} across "
                    f"{count} transaction{'' if count == 1 else 's'} in {today.year} so far."
                ),
                "intent": "year_spend",
                "data": {"year": today.year, "total": round(total, 2), "tx_count": count},
                "suggestions": [
                    "How much have I saved this year?",
                    "What is my highest expense category?",
                    "Compare this month with last month",
                ],
            }
        if "last month" in text or "previous month" in text:
            return _handle_month_spend(user_id, today, currency_symbol, use_last_month=True)
        return _handle_month_spend(user_id, today, currency_symbol, use_last_month=False)

    return _fallback_response()
