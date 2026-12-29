"""Bank message routes: paste, check, and receive messages from the user's phone."""

from flask import (
    Blueprint, abort, flash, jsonify, make_response, redirect, render_template, request,
    session, url_for,
)
from app import csrf
from app.decorators import login_required
from app.models import audit_model, bank_message_model
from app.services import bank_message_service as service

bank_message_bp = Blueprint("bank_messages", __name__)

_RESULTS = [
    ("saved", "added"),
    ("pending", "to check below"),
    ("skipped", "not counted, as you chose before"),
    ("repeat", "already received"),
    ("ignored", "not a completed payment"),
]


def _render(user_id, link_url=None):
    pending = bank_message_model.list_pending(user_id)
    for payment in pending:
        payment["choices"] = service.choices_for(payment["direction"])
    response = make_response(
        render_template(
            "bank_messages/index.html",
            pending=pending,
            recent=bank_message_model.list_recent(user_id),
            has_link=bank_message_model.has_link(user_id),
            link_url=link_url,
        )
    )
    if link_url:
        response.headers["Cache-Control"] = "no-store"
    return response


@bank_message_bp.route("/bank-messages")
@login_required
def index():
    """Show the paste box, payments to check, and recent payments."""
    return _render(session["user_id"])


@bank_message_bp.route("/bank-messages/paste", methods=["POST"])
@login_required
def paste():
    """Read one or more pasted messages."""
    text = request.form.get("messages", "")
    if not text.strip():
        flash("Please paste a bank message first.", "danger")
        return redirect(url_for("bank_messages.index"))
    try:
        counts = service.receive_many(session["user_id"], text)
    except ValueError as exc:
        flash(str(exc), "danger")
        return redirect(url_for("bank_messages.index"))
    summary = ", ".join(f"{counts[key]} {label}" for key, label in _RESULTS if key in counts)
    good = counts.get("saved") or counts.get("pending")
    flash(f"Done: {summary}.", "success" if good else "warning")
    return redirect(url_for("bank_messages.index"))


@bank_message_bp.route("/bank-messages/<int:payment_id>", methods=["POST"])
@login_required
def resolve(payment_id):
    """Save, or don't count, one waiting payment."""
    try:
        payment = service.resolve(
            session["user_id"], payment_id, request.form.get("choice"),
            request.form.get("name"), remember=request.form.get("remember") == "1",
        )
    except ValueError as exc:
        flash(str(exc), "danger")
        return redirect(url_for("bank_messages.index"))
    if payment is None:
        abort(404)
    skipped = request.form.get("choice") == service.SKIP
    flash("Okay, that payment won't be counted." if skipped else "Payment saved.", "success")
    return redirect(url_for("bank_messages.index"))


@bank_message_bp.route("/bank-messages/<int:payment_id>/forget", methods=["POST"])
@login_required
def forget(payment_id):
    """Ask again next time for this payee."""
    payment = service.forget(session["user_id"], payment_id)
    if payment is None:
        abort(404)
    flash(f"Your saved choice for {payment['payee']} was removed.", "info")
    return redirect(url_for("bank_messages.index"))


@bank_message_bp.route("/bank-messages/link", methods=["POST"])
@login_required
def create_link():
    """Create a new secret phone link and show it once."""
    user_id = session["user_id"]
    token = service.create_link_token(user_id)
    audit_model.log_event(user_id, "bank_link.created", "New phone link created")
    return _render(user_id, url_for("bank_messages.receive", token=token, _external=True))


@bank_message_bp.route("/bank-messages/link/delete", methods=["POST"])
@login_required
def delete_link():
    """Turn off the phone link."""
    user_id = session["user_id"]
    bank_message_model.delete_link(user_id)
    audit_model.log_event(user_id, "bank_link.deleted", "Phone link turned off")
    flash("The phone link is off. Your phone can no longer add payments.", "info")
    return redirect(url_for("bank_messages.index"))


@bank_message_bp.route("/hooks/bank-message/<token>", methods=["POST"])
@csrf.exempt
def receive(token):
    """Receive one message from the user's phone. The secret link is the login."""
    user_id = service.link_owner(token)
    if user_id is None:
        return jsonify({"status": "unknown link"}), 404
    if (request.content_length or 0) > 8000:
        return jsonify({"status": "too long"}), 413
    # Read the raw body, whatever content type the phone app sends
    text = request.get_data(cache=False).decode("utf-8", errors="replace")
    return jsonify({"status": service.receive(user_id, text, notify=True)})
