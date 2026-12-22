"""Savings goals routes: list with projections, create, contribute, and delete."""

from datetime import date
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
from app.forms.fintech_forms import GoalContributeForm, GoalForm
from app.models import audit_model, goal_model

goal_bp = Blueprint("goals", __name__, url_prefix="/goals")


def _to_date_or_none(value):
    """Convert a date or ISO string into datetime.date, or None when empty."""
    if not value:
        return None
    if isinstance(value, date):
        return value
    return date.fromisoformat(str(value)[:10])


def _enrich_goal(raw_goal, today):
    """Attach progress percentage, remaining balance, and monthly savings projections."""
    goal = dict(raw_goal)
    target = round(float(goal.get("target_amount") or 0), 2)
    current = round(float(goal.get("current_amount") or 0), 2)
    remaining = round(max(target - current, 0.0), 2)
    progress_pct = (
        round(min((current / target) * 100.0, 100.0), 1) if target > 0 else 0.0
    )
    is_completed = target > 0 and current >= target

    target_date = _to_date_or_none(goal.get("target_date"))
    months_left = None
    required_monthly = None
    if target_date is not None:
        if target_date <= today:
            months_left = 0
            required_monthly = remaining
        else:
            month_diff = (target_date.year - today.year) * 12 + (
                target_date.month - today.month
            )
            months_left = max(1, month_diff)
            required_monthly = (
                round(remaining / months_left, 2) if remaining > 0 else 0.0
            )

    goal.update(
        {
            "target_amount": target,
            "current_amount": current,
            "remaining": remaining,
            "progress_pct": progress_pct,
            "is_completed": is_completed,
            "target_date": target_date,
            "months_left": months_left,
            "required_monthly": required_monthly,
        }
    )
    return goal


def _build_goals_context(user_id, form=None, contribute_form=None):
    """Fetch, enrich, and summarize all savings goals for the logged-in user."""
    today = date.today()
    raw_goals = goal_model.list_goals(user_id)
    goals = [_enrich_goal(row, today) for row in raw_goals]

    total_target = round(sum(g["target_amount"] for g in goals), 2)
    total_saved = round(sum(g["current_amount"] for g in goals), 2)
    total_remaining = round(max(total_target - total_saved, 0.0), 2)
    overall_pct = (
        round(min((total_saved / total_target) * 100.0, 100.0), 1)
        if total_target > 0
        else 0.0
    )
    completed_count = sum(1 for g in goals if g["is_completed"])

    summary = {
        "total_target": total_target,
        "total_saved": total_saved,
        "total_remaining": total_remaining,
        "overall_pct": overall_pct,
        "completed_count": completed_count,
        "active_count": len(goals) - completed_count,
        "goal_count": len(goals),
    }

    return {
        "goals": goals,
        "form": form or GoalForm(),
        "contribute_form": contribute_form or GoalContributeForm(),
        "summary": summary,
    }


@goal_bp.route("", methods=["GET"])
@login_required
def index():
    """Render savings goals dashboard with projections and contribution forms."""
    context = _build_goals_context(session["user_id"])
    return render_template("goals/index.html", **context)


@goal_bp.route("", methods=["POST"])
@login_required
def add():
    """Create a new savings goal for the logged-in user."""
    user_id = session["user_id"]
    form = GoalForm()
    if form.validate_on_submit():
        title = (form.title.data or "").strip()
        goal_model.create_goal(
            user_id=user_id,
            title=title,
            target_amount=form.target_amount.data,
            current_amount=form.current_amount.data or 0,
            target_date=form.target_date.data,
            icon=form.icon.data,
            color=form.color.data,
        )
        audit_model.log_event(
            user_id,
            "goal.created",
            f"Created goal '{title}' with target {float(form.target_amount.data):.2f}",
        )
        flash(f"Savings goal '{title}' created!", "success")
        return redirect(url_for("goals.index"))

    context = _build_goals_context(user_id, form=form)
    flash("Please correct the errors in the goal form.", "danger")
    return render_template("goals/index.html", **context), 400


@goal_bp.route("/<int:goal_id>/contribute", methods=["POST"])
@login_required
def contribute(goal_id):
    """Add a contribution to a savings goal strictly owned by the logged-in user."""
    user_id = session["user_id"]
    goal = goal_model.get_goal_by_id(goal_id, user_id)
    if not goal:
        abort(404)

    contribute_form = GoalContributeForm()
    if contribute_form.validate_on_submit():
        amount = contribute_form.amount.data
        goal_model.contribute_to_goal(goal_id, user_id, amount)
        audit_model.log_event(
            user_id,
            "goal.contributed",
            f"Contributed {float(amount):.2f} to goal #{goal_id} ({goal.get('title', '')})",
        )
        flash(f"Added contribution to '{goal['title']}'!", "success")
        return redirect(url_for("goals.index"))

    context = _build_goals_context(user_id, contribute_form=contribute_form)
    flash("Please enter a valid positive contribution amount.", "danger")
    return render_template("goals/index.html", **context), 400


@goal_bp.route("/<int:goal_id>/delete", methods=["POST"])
@login_required
def delete(goal_id):
    """Delete a savings goal strictly owned by the logged-in user."""
    user_id = session["user_id"]
    goal = goal_model.get_goal_by_id(goal_id, user_id)
    if not goal:
        abort(404)

    deleted = goal_model.delete_goal(goal_id, user_id)
    if not deleted:
        abort(404)

    audit_model.log_event(
        user_id,
        "goal.deleted",
        f"Deleted goal #{goal_id} ({goal.get('title', 'unknown')})",
    )
    flash("Savings goal removed.", "info")
    return redirect(url_for("goals.index"))
