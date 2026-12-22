"""Landing page and authenticated user profile routes."""

from flask import Blueprint, flash, redirect, render_template, session, url_for
from app.decorators import login_required
from app.forms.auth_forms import ChangePasswordForm
from app.models import audit_model, transaction_model, user_model
from app.services import auth_service

main_bp = Blueprint("main", __name__)


@main_bp.route("/")
def landing():
    """Public landing page highlighting features and quick entry actions."""
    if session.get("user_id"):
        return redirect(url_for("dashboard.index"))
    return render_template("landing.html")


@main_bp.route("/profile", methods=["GET"])
@login_required
def profile():
    """Display user account details, lifetime stats, audit log, and password change form."""
    user_id = session["user_id"]
    user = user_model.get_user_by_id(user_id)
    if not user:
        session.clear()
        flash("Your session expired. Please sign in again.", "warning")
        return redirect(url_for("auth.login"))

    stats = transaction_model.get_user_lifetime_stats(user_id)
    audit_events = audit_model.list_recent_events(user_id, limit=15)
    form = ChangePasswordForm()
    return render_template(
        "profile/index.html",
        user=user,
        stats=stats,
        audit_events=audit_events,
        form=form,
    )


@main_bp.route("/profile/change-password", methods=["POST"])
@login_required
def change_password():
    """Handle authenticated password updates."""
    user_id = session["user_id"]
    user = user_model.get_user_by_id(user_id)
    if not user:
        session.clear()
        return redirect(url_for("auth.login"))

    form = ChangePasswordForm()
    stats = transaction_model.get_user_lifetime_stats(user_id)
    audit_events = audit_model.list_recent_events(user_id, limit=15)

    if form.validate_on_submit():
        ok, message = auth_service.change_user_password(
            user_id=user_id,
            current_password=form.current_password.data,
            new_password=form.new_password.data,
        )
        if ok:
            audit_model.log_event(user_id, "auth.password_changed", "Updated account password")
        flash(message, "success" if ok else "danger")
        if ok:
            return redirect(url_for("main.profile"))
    else:
        flash("Please correct the highlighted password errors.", "danger")

    return (
        render_template(
            "profile/index.html",
            user=user,
            stats=stats,
            audit_events=audit_events,
            form=form,
        ),
        400,
    )
