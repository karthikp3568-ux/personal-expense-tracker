"""Smart notification generator respecting user preferences and deduplication."""

from datetime import date, timedelta
from app.models import (
    goal_model,
    income_model,
    notification_model,
    recurring_model,
    settings_model,
    subscription_model,
    transaction_model,
)
from app.services import intelligence_service


def _as_date(value):
    """Normalize a date instance or ISO YYYY-MM-DD string to datetime.date."""
    if isinstance(value, date):
        return value
    return date.fromisoformat(str(value)[:10])


def _fmt_money(amount, symbol):
    return f"{symbol}{float(amount or 0):,.2f}"


def _generate_budget_alerts(user_id, today, symbol):
    created = 0
    statuses = intelligence_service.compute_budget_status(
        user_id, reference_date=today
    )
    period = f"{today.year}-{today.month:02d}"
    for item in statuses:
        percent = float(item.get("percent_used") or 0)
        cat = item.get("category", "ALL")
        label = "Overall Monthly" if cat == "ALL" else cat
        spent = _fmt_money(item.get("spent"), symbol)
        limit = _fmt_money(item.get("monthly_limit"), symbol)

        for threshold in (75, 90, 100):
            if percent < threshold:
                continue
            if threshold == 100:
                severity = "danger"
                title = f"Budget Limit Reached: {label}"
                msg = (
                    f"You have spent {spent} of your {limit} budget "
                    f"({percent:.1f}% used)."
                )
            elif threshold == 90:
                severity = "warning"
                title = f"Budget Alert (90%): {label}"
                msg = (
                    f"You have reached {percent:.1f}% of your {label} budget "
                    f"({spent} / {limit})."
                )
            else:
                severity = "info"
                title = f"Budget Heads-Up (75%): {label}"
                msg = (
                    f"You have used {percent:.1f}% of your {label} budget "
                    f"({spent} / {limit})."
                )

            dedup_key = f"budget:{period}:{cat}:{threshold}"
            notif_id = notification_model.create_notification(
                user_id=user_id,
                notif_type="budget",
                title=title,
                message=msg,
                severity=severity,
                dedup_key=dedup_key,
            )
            if notif_id is not None:
                created += 1
    return created


def _generate_recurring_alerts(user_id, today, symbol):
    created = 0
    cutoff = today + timedelta(days=7)
    bills = recurring_model.list_recurring(user_id, active_only=True)
    for bill in bills:
        raw_due = bill.get("next_due_date")
        if raw_due is None:
            continue
        due_date = _as_date(raw_due)
        if due_date > cutoff:
            continue

        days_until = (due_date - today).days
        desc = bill.get("description", "Recurring bill")
        amt = _fmt_money(bill.get("amount"), symbol)

        if days_until < 0:
            days_late = abs(days_until)
            suffix = "overdue"
            severity = "danger"
            title = f"Overdue Bill: {desc}"
            msg = (
                f"{desc} ({amt}) was due {days_late} day"
                f"{'' if days_late == 1 else 's'} ago on {due_date.isoformat()}."
            )
        elif days_until == 0:
            suffix = "today"
            severity = "warning"
            title = f"Bill Due Today: {desc}"
            msg = f"{desc} ({amt}) is due today ({due_date.isoformat()})."
        else:
            suffix = "upcoming"
            severity = "info"
            title = f"Upcoming Bill: {desc}"
            msg = (
                f"{desc} ({amt}) is due in {days_until} day"
                f"{'' if days_until == 1 else 's'} on {due_date.isoformat()}."
            )

        dedup_key = f"recurring:{bill['id']}:{due_date.isoformat()}:{suffix}"
        notif_id = notification_model.create_notification(
            user_id=user_id,
            notif_type="recurring",
            title=title,
            message=msg,
            severity=severity,
            dedup_key=dedup_key,
        )
        if notif_id is not None:
            created += 1
    return created


def _generate_subscription_alerts(user_id, today, symbol):
    created = 0
    cutoff = today + timedelta(days=7)
    subs = subscription_model.list_subscriptions(user_id, status="active")
    for sub in subs:
        raw_renewal = sub.get("renewal_date")
        if raw_renewal is None:
            continue
        renewal = _as_date(raw_renewal)
        if renewal > cutoff:
            continue

        days_until = (renewal - today).days
        name = sub.get("name", "Subscription")
        price = _fmt_money(sub.get("price"), symbol)
        if days_until < 0:
            days_late = abs(days_until)
            severity = "danger"
            title = f"Overdue Subscription: {name}"
            msg = (
                f"{name} ({price}, {sub.get('billing_cycle')}) was due "
                f"{days_late} day{'' if days_late == 1 else 's'} ago on {renewal.isoformat()}."
            )
            dedup_key = f"subscription:{sub['id']}:{renewal.isoformat()}:overdue"
        else:
            severity = "warning" if days_until <= 2 else "info"
            when = (
                "today"
                if days_until == 0
                else f"in {days_until} day{'' if days_until == 1 else 's'}"
            )
            title = f"Subscription Renewal: {name}"
            msg = f"{name} ({price}, {sub.get('billing_cycle')}) renews {when} on {renewal.isoformat()}."
            dedup_key = f"subscription:{sub['id']}:{renewal.isoformat()}"
        notif_id = notification_model.create_notification(
            user_id=user_id,
            notif_type="subscription",
            title=title,
            message=msg,
            severity=severity,
            dedup_key=dedup_key,
        )
        if notif_id is not None:
            created += 1
    return created


def _generate_goal_alerts(user_id, symbol):
    created = 0
    goals = goal_model.list_goals(user_id)
    for goal in goals:
        target = float(goal.get("target_amount") or 0)
        current = float(goal.get("current_amount") or 0)
        if target <= 0:
            continue
        pct = (current / target) * 100.0
        title_text = goal.get("title", "Savings Goal")

        for milestone in (50, 75, 100):
            if pct < milestone:
                continue
            if milestone == 100:
                severity = "success"
                title = f"Goal Achieved: {title_text}"
                msg = (
                    f"Congratulations! You reached 100% of {title_text} "
                    f"({_fmt_money(current, symbol)} / {_fmt_money(target, symbol)})."
                )
            else:
                severity = "info"
                title = f"Goal Milestone ({milestone}%): {title_text}"
                msg = (
                    f"You are {pct:.1f}% toward {title_text} "
                    f"({_fmt_money(current, symbol)} / {_fmt_money(target, symbol)})."
                )
            dedup_key = f"goal:{goal['id']}:{milestone}"
            notif_id = notification_model.create_notification(
                user_id=user_id,
                notif_type="goal",
                title=title,
                message=msg,
                severity=severity,
                dedup_key=dedup_key,
            )
            if notif_id is not None:
                created += 1
    return created


def _generate_monthly_summary(user_id, today, symbol):
    spend_row = transaction_model.get_period_total(user_id, today.year, today.month)
    income_row = income_model.get_period_income_total(user_id, today.year, today.month)
    total_spent = float(spend_row["total"] or 0) if spend_row else 0.0
    total_income = float(income_row["total"] or 0) if income_row else 0.0
    net = total_income - total_spent
    month_label = today.strftime("%B %Y")
    period = f"{today.year}-{today.month:02d}"

    title = f"Monthly Summary: {month_label}"
    msg = (
        f"Income: {_fmt_money(total_income, symbol)} | "
        f"Expenses: {_fmt_money(total_spent, symbol)} | "
        f"Net: {_fmt_money(net, symbol)}."
    )
    notif_id = notification_model.create_notification(
        user_id=user_id,
        notif_type="summary",
        title=title,
        message=msg,
        severity="info",
        dedup_key=f"summary:{period}",
    )
    return 1 if notif_id is not None else 0


def generate_notifications_for_user(user_id, reference_date=None):
    """Generate deduplicated notifications for user_id per user_settings toggles.

    Returns the count of newly created notifications.
    """
    today = _as_date(reference_date) if reference_date is not None else date.today()
    settings = settings_model.get_settings(user_id)
    symbol = settings.get("currency_symbol") or "₹"
    created = 0

    if settings.get("notify_budget"):
        created += _generate_budget_alerts(user_id, today, symbol)
    if settings.get("notify_recurring"):
        created += _generate_recurring_alerts(user_id, today, symbol)
    if settings.get("notify_subscriptions"):
        created += _generate_subscription_alerts(user_id, today, symbol)
    if settings.get("notify_goals"):
        created += _generate_goal_alerts(user_id, symbol)
    if settings.get("notify_summary"):
        created += _generate_monthly_summary(user_id, today, symbol)

    return created
