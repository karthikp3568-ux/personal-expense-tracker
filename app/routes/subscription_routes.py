"""Subscription tracker routes: list, add, toggle status, and delete."""

from datetime import date, timedelta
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
from app.forms.v3_forms import SubscriptionForm
from app.models import audit_model, subscription_model

subscription_bp = Blueprint("subscriptions", __name__, url_prefix="/subscriptions")


def _to_date(value):
    if isinstance(value, date):
        return value
    return date.fromisoformat(str(value)[:10])


def _monthly_equiv(price, cycle):
    amount = float(price or 0)
    if cycle == "weekly":
        return amount * (52.0 / 12.0)
    if cycle == "monthly":
        return amount
    if cycle == "quarterly":
        return amount / 3.0
    if cycle == "yearly":
        return amount / 12.0
    return 0.0


def _build_context(user_id, form):
    today = date.today()
    soon_cutoff = today + timedelta(days=7)
    raw_subs = subscription_model.list_subscriptions(user_id)
    totals = subscription_model.compute_subscription_totals(raw_subs, reference_date=today)

    subs = []
    for row in raw_subs:
        sub = dict(row)
        renewal = _to_date(sub["renewal_date"]) if sub.get("renewal_date") else None
        is_active = sub.get("status") == "active"
        sub["renewal_date"] = renewal
        sub["is_active"] = is_active
        sub["is_upcoming"] = bool(is_active and renewal and today <= renewal <= soon_cutoff)
        sub["is_overdue"] = bool(is_active and renewal and renewal < today)
        sub["days_until"] = (renewal - today).days if renewal else None
        sub["monthly_equiv"] = round(_monthly_equiv(sub.get("price"), sub.get("billing_cycle")), 2)
        subs.append(sub)

    return {
        "subscriptions": subs,
        "totals": totals,
        "form": form,
        "today": today,
    }


@subscription_bp.route("", methods=["GET"])
@login_required
def index():
    """Display tracked subscriptions, cost totals, and upcoming renewals."""
    context = _build_context(session["user_id"], SubscriptionForm())
    return render_template("subscriptions/index.html", **context)


@subscription_bp.route("", methods=["POST"])
@login_required
def add():
    """Create a new tracked subscription for the logged-in user."""
    user_id = session["user_id"]
    form = SubscriptionForm()
    if form.validate_on_submit():
        name = (form.name.data or "").strip()
        notes = (form.notes.data or "").strip()
        subscription_model.create_subscription(
            user_id=user_id,
            name=name,
            category=form.category.data,
            price=form.price.data,
            billing_cycle=form.billing_cycle.data,
            renewal_date=form.renewal_date.data,
            notes=notes,
        )
        audit_model.log_event(
            user_id,
            "subscription.created",
            f"Added {form.billing_cycle.data} subscription '{name}' ({float(form.price.data):.2f})",
        )
        flash(f"Subscription '{name}' added successfully!", "success")
        return redirect(url_for("subscriptions.index"))

    context = _build_context(user_id, form)
    flash("Please correct the errors in the subscription form.", "danger")
    return render_template("subscriptions/index.html", **context), 400


@subscription_bp.route("/<int:sub_id>/toggle", methods=["POST"])
@login_required
def toggle(sub_id):
    """Toggle a subscription between active and cancelled."""
    user_id = session["user_id"]
    sub = subscription_model.get_subscription_by_id(sub_id, user_id)
    if not sub:
        abort(404)

    new_status = subscription_model.toggle_status(sub_id, user_id)
    if not new_status:
        abort(404)

    audit_model.log_event(
        user_id,
        "subscription.toggled",
        f"Subscription #{sub_id} ({sub.get('name', 'unknown')}) marked {new_status}",
    )
    flash(f"Subscription '{sub['name']}' marked as {new_status}.", "info")
    return redirect(url_for("subscriptions.index"))


@subscription_bp.route("/<int:sub_id>/delete", methods=["POST"])
@login_required
def delete(sub_id):
    """Delete a subscription strictly owned by the logged-in user."""
    user_id = session["user_id"]
    sub = subscription_model.get_subscription_by_id(sub_id, user_id)
    if not sub:
        abort(404)

    deleted = subscription_model.delete_subscription(sub_id, user_id)
    if not deleted:
        abort(404)

    audit_model.log_event(
        user_id,
        "subscription.deleted",
        f"Deleted subscription #{sub_id} ({sub.get('name', 'unknown')})",
    )
    flash("Subscription deleted successfully.", "info")
    return redirect(url_for("subscriptions.index"))
