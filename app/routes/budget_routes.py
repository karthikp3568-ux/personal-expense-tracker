"""Monthly budget management routes: view statuses, upsert, and delete."""

from flask import (
    Blueprint,
    abort,
    flash,
    redirect,
    render_template,
    session,
    url_for,
)
from app.decorators import login_required
from app.forms.fintech_forms import BudgetForm
from app.models import audit_model, budget_model
from app.services import intelligence_service

budget_bp = Blueprint("budgets", __name__, url_prefix="/budgets")


def _summarize_budgets(statuses):
    """Aggregate overall budget limit, spend, remaining balance, and alert count."""
    overall_entry = next(
        (item for item in statuses if item.get("category") == "ALL"), None
    )
    category_entries = [item for item in statuses if item.get("category") != "ALL"]

    if overall_entry is not None:
        overall_limit = round(float(overall_entry.get("monthly_limit") or 0), 2)
        overall_spent = round(float(overall_entry.get("spent") or 0), 2)
    else:
        overall_limit = round(
            sum(float(item.get("monthly_limit") or 0) for item in category_entries), 2
        )
        overall_spent = round(
            sum(float(item.get("spent") or 0) for item in category_entries), 2
        )

    remaining = round(overall_limit - overall_spent, 2)
    percent_used = (
        round((overall_spent / overall_limit) * 100.0, 1) if overall_limit > 0 else 0.0
    )

    alert_statuses = {"warning", "exceeded", "over", "alert"}
    alert_count = sum(
        1
        for item in statuses
        if item.get("status") in alert_statuses
        or item.get("is_alert")
        or item.get("is_warning")
        or item.get("is_exceeded")
    )
    exceeded_count = sum(
        1
        for item in statuses
        if item.get("status") in {"exceeded", "over"} or item.get("is_exceeded")
    )

    return {
        "overall_limit": overall_limit,
        "overall_spent": overall_spent,
        "remaining": remaining,
        "percent_used": percent_used,
        "alert_count": alert_count,
        "exceeded_count": exceeded_count,
        "budget_count": len(statuses),
    }


@budget_bp.route("", methods=["GET"])
@login_required
def index():
    """Display active monthly budgets with live spending progress and alerts."""
    user_id = session["user_id"]
    statuses = intelligence_service.compute_budget_status(user_id)
    summary = _summarize_budgets(statuses)
    form = BudgetForm()
    return render_template(
        "budgets/index.html",
        statuses=statuses,
        form=form,
        summary=summary,
    )


@budget_bp.route("", methods=["POST"])
@login_required
def save():
    """Create or update a monthly budget threshold for the logged-in user."""
    user_id = session["user_id"]
    form = BudgetForm()
    if form.validate_on_submit():
        category = form.category.data
        monthly_limit = form.monthly_limit.data
        alert_threshold = form.alert_threshold.data
        budget_model.upsert_budget(
            user_id=user_id,
            category=category,
            monthly_limit=monthly_limit,
            alert_threshold=alert_threshold,
        )
        audit_model.log_event(
            user_id,
            "budget.saved",
            f"Saved budget for {category}: {float(monthly_limit):.2f} (alert {alert_threshold}%)",
        )
        label = "Overall Monthly Budget" if category == "ALL" else category
        flash(f"Budget saved for {label}.", "success")
        return redirect(url_for("budgets.index"))

    statuses = intelligence_service.compute_budget_status(user_id)
    summary = _summarize_budgets(statuses)
    flash("Please correct the errors in the budget form.", "danger")
    return (
        render_template(
            "budgets/index.html",
            statuses=statuses,
            form=form,
            summary=summary,
        ),
        400,
    )


@budget_bp.route("/<int:budget_id>/delete", methods=["POST"])
@login_required
def delete(budget_id):
    """Delete a budget strictly owned by the logged-in user."""
    user_id = session["user_id"]
    existing = budget_model.get_budget_by_id(budget_id, user_id)
    if not existing:
        abort(404)

    deleted = budget_model.delete_budget(budget_id, user_id)
    if not deleted:
        abort(404)

    audit_model.log_event(
        user_id,
        "budget.deleted",
        f"Deleted budget #{budget_id} ({existing.get('category', 'unknown')})",
    )
    flash("Budget removed successfully.", "info")
    return redirect(url_for("budgets.index"))
