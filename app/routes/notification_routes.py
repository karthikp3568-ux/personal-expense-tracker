"""Smart notification center routes and unread badge JSON endpoint."""

from flask import (
    Blueprint,
    abort,
    flash,
    jsonify,
    redirect,
    render_template,
    request,
    session,
    url_for,
)
from app.decorators import login_required
from app.models import notification_model
from app.services import notification_service

notification_bp = Blueprint("notifications", __name__, url_prefix="/notifications")


@notification_bp.route("", methods=["GET"])
@login_required
def index():
    """Auto-generate latest notifications and render the notification center."""
    user_id = session["user_id"]
    notification_service.generate_notifications_for_user(user_id)
    filter_mode = request.args.get("filter", "all")
    unread_only = filter_mode == "unread"
    notifications = notification_model.list_notifications(
        user_id, unread_only=unread_only, limit=100
    )
    unread_count = notification_model.count_unread(user_id)
    return render_template(
        "notifications/index.html",
        notifications=notifications,
        unread_count=unread_count,
        filter_mode=filter_mode,
    )


@notification_bp.route("/refresh", methods=["POST"])
@login_required
def refresh():
    """Manually trigger notification generation for the current user."""
    user_id = session["user_id"]
    created = notification_service.generate_notifications_for_user(user_id)
    if created > 0:
        flash(
            f"Generated {created} new notification{'' if created == 1 else 's'}.",
            "success",
        )
    else:
        flash("You are all caught up — no new notifications right now.", "info")
    return redirect(url_for("notifications.index"))


@notification_bp.route("/<int:notif_id>/read", methods=["POST"])
@login_required
def mark_read(notif_id):
    """Mark a single notification as read."""
    user_id = session["user_id"]
    updated = notification_model.mark_read(notif_id, user_id)
    if updated == 0:
        abort(404)
    return redirect(url_for("notifications.index"))


@notification_bp.route("/read-all", methods=["POST"])
@login_required
def mark_all_read():
    """Mark all unread notifications as read."""
    user_id = session["user_id"]
    count = notification_model.mark_all_read(user_id)
    if count > 0:
        flash(
            f"Marked {count} notification{'' if count == 1 else 's'} as read.",
            "success",
        )
    else:
        flash("No unread notifications to mark.", "info")
    return redirect(url_for("notifications.index"))


@notification_bp.route("/<int:notif_id>/delete", methods=["POST"])
@login_required
def delete(notif_id):
    """Delete a notification strictly owned by the logged-in user."""
    user_id = session["user_id"]
    deleted = notification_model.delete_notification(notif_id, user_id)
    if deleted == 0:
        abort(404)
    flash("Notification deleted.", "info")
    return redirect(url_for("notifications.index"))


@notification_bp.route("/api/unread", methods=["GET"])
@login_required
def api_unread():
    """Return unread notification count as JSON for topbar badges."""
    user_id = session["user_id"]
    unread_count = notification_model.count_unread(user_id)
    return jsonify({"unread_count": unread_count})
