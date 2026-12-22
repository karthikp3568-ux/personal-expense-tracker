"""Shared expenses & split groups routes (/shared)."""

from datetime import date
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from flask import (
    Blueprint,
    abort,
    flash,
    redirect,
    render_template,
    request,
    session,
    url_for,
)
from app.constants import CATEGORIES
from app.decorators import login_required
from app.models import audit_model, shared_model, user_model
from app.services import shared_service

shared_bp = Blueprint("shared", __name__, url_prefix="/shared")


def _require_group_access(group_id, user_id):
    """Ensure group exists (404) and user is authorized (403)."""
    group = shared_model.get_group_by_id(group_id)
    if not group:
        abort(404)
    if not shared_model.is_group_member(group_id, user_id):
        abort(403)
    return group


def _parse_iso_date(raw_value, fallback=None):
    """Parse an ISO YYYY-MM-DD string into a date, or return fallback if empty."""
    cleaned = (raw_value or "").strip()
    if not cleaned:
        return fallback
    return date.fromisoformat(cleaned)


def _parse_positive_amount(raw_value, label="Amount"):
    """Parse a strictly positive finite Decimal rounded to two places."""
    cleaned = (raw_value or "").strip()
    if not cleaned:
        raise ValueError(f"{label} is required.")
    try:
        dec = Decimal(cleaned)
    except (InvalidOperation, ValueError) as exc:
        raise ValueError(f"{label} must be a valid number.") from exc
    if not dec.is_finite() or dec <= 0:
        raise ValueError(f"{label} must be greater than zero.")
    return dec.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def _parse_int(raw_value, label="ID"):
    """Parse a positive integer form value."""
    try:
        val = int(str(raw_value).strip())
    except (TypeError, ValueError) as exc:
        raise ValueError(f"Invalid {label}.") from exc
    if val <= 0:
        raise ValueError(f"Invalid {label}.")
    return val


@shared_bp.route("", methods=["GET"])
@login_required
def index():
    """List authorized expense groups and render the create-group form."""
    user_id = session["user_id"]
    raw_groups = shared_model.list_user_groups(user_id)
    groups = []
    for row in raw_groups:
        item = dict(row)
        item["member_count"] = int(item.get("member_count") or 0)
        item["expense_count"] = int(item.get("expense_count") or 0)
        item["total_spent"] = round(float(item.get("total_spent") or 0), 2)
        item["is_creator"] = item.get("created_by") == user_id
        groups.append(item)

    summary = {
        "group_count": len(groups),
        "total_spent": round(sum(g["total_spent"] for g in groups), 2),
        "total_expenses": sum(g["expense_count"] for g in groups),
    }
    return render_template("shared/index.html", groups=groups, summary=summary)


@shared_bp.route("", methods=["POST"])
@login_required
def create_group():
    """Create a new shared expense group with the current user as first member."""
    user_id = session["user_id"]
    name = (request.form.get("name") or "").strip()
    description = (request.form.get("description") or "").strip()

    if not name:
        flash("Group name is required.", "danger")
        return redirect(url_for("shared.index"))
    if len(name) > 100:
        flash("Group name must be 100 characters or fewer.", "danger")
        return redirect(url_for("shared.index"))
    if len(description) > 255:
        flash("Description must be 255 characters or fewer.", "danger")
        return redirect(url_for("shared.index"))

    group_id = shared_model.create_group(name, description, user_id)
    audit_model.log_event(
        user_id,
        "shared.group_created",
        f"Created shared expense group '{name}' (#{group_id})",
    )
    flash(f"Group '{name}' created!", "success")
    return redirect(url_for("shared.detail", group_id=group_id))


@shared_bp.route("/<int:group_id>", methods=["GET"])
@login_required
def detail(group_id):
    """Display group ledger, member balances, simplified debts, expenses, and settlements."""
    user_id = session["user_id"]
    group = _require_group_access(group_id, user_id)

    balances = shared_service.compute_group_balances(group_id)
    members = balances["members"]
    expenses = shared_model.list_group_expenses(group_id)
    settlements = shared_model.list_settlements(group_id)

    current_member = next(
        (m for m in members if m.get("user_id") == user_id), None
    )
    current_net = current_member["net_balance"] if current_member else 0.0

    return render_template(
        "shared/detail.html",
        group=group,
        members=members,
        simplified_debts=balances["simplified_debts"],
        total_spent=balances["total_spent"],
        expenses=expenses,
        settlements=settlements,
        categories=CATEGORIES,
        today_iso=date.today().isoformat(),
        is_creator=(group["created_by"] == user_id),
        current_member_id=current_member["id"] if current_member else None,
        current_net=current_net,
    )


@shared_bp.route("/<int:group_id>/members", methods=["POST"])
@login_required
def add_member(group_id):
    """Add a member to the group, auto-linking user_id if email matches a registered user."""
    user_id = session["user_id"]
    _require_group_access(group_id, user_id)

    display_name = (request.form.get("display_name") or "").strip()
    email = (request.form.get("email") or "").strip().lower()

    if not display_name:
        flash("Member name is required.", "danger")
        return redirect(url_for("shared.detail", group_id=group_id))
    if len(display_name) > 80:
        flash("Member name must be 80 characters or fewer.", "danger")
        return redirect(url_for("shared.detail", group_id=group_id))
    if email and ("@" not in email or len(email) > 120):
        flash("Please provide a valid email address.", "danger")
        return redirect(url_for("shared.detail", group_id=group_id))

    linked_user_id = None
    if email:
        matched_user = user_model.get_user_by_email(email)
        if matched_user:
            linked_user_id = matched_user["id"]

    existing_members = shared_model.list_members(group_id)
    for existing in existing_members:
        if email and existing.get("email") and existing["email"].lower() == email:
            flash(f"A member with email {email} is already in this group.", "warning")
            return redirect(url_for("shared.detail", group_id=group_id))
        if linked_user_id and existing.get("user_id") == linked_user_id:
            flash("That registered user is already a member of this group.", "warning")
            return redirect(url_for("shared.detail", group_id=group_id))

    shared_model.add_member(
        group_id=group_id,
        display_name=display_name,
        email=email or None,
        user_id=linked_user_id,
    )
    if linked_user_id:
        flash(f"Added {display_name} and linked their registered account!", "success")
    else:
        flash(f"Added {display_name} to the group!", "success")
    return redirect(url_for("shared.detail", group_id=group_id))


@shared_bp.route("/<int:group_id>/expenses", methods=["POST"])
@login_required
def add_expense(group_id):
    """Add a shared expense with equal or custom splits."""
    user_id = session["user_id"]
    _require_group_access(group_id, user_id)

    members = shared_model.list_members(group_id)
    member_id_set = {m["id"] for m in members}

    description = (request.form.get("description") or "").strip()
    category = (request.form.get("category") or "Miscellaneous").strip()
    split_type = (request.form.get("split_type") or "equal").strip().lower()

    if not description or len(description) > 255:
        flash("Please provide a valid expense description (max 255 chars).", "danger")
        return redirect(url_for("shared.detail", group_id=group_id))
    if category not in CATEGORIES:
        category = "Miscellaneous"
    if split_type not in {"equal", "custom"}:
        flash("Invalid split type selected.", "danger")
        return redirect(url_for("shared.detail", group_id=group_id))

    try:
        amount = _parse_positive_amount(request.form.get("amount"), "Amount")
        paid_by_member_id = _parse_int(
            request.form.get("paid_by_member_id"), "payer"
        )
        expense_date = _parse_iso_date(
            request.form.get("expense_date"), fallback=date.today()
        )
    except ValueError as exc:
        flash(str(exc), "danger")
        return redirect(url_for("shared.detail", group_id=group_id))

    if paid_by_member_id not in member_id_set:
        flash("Selected payer does not belong to this group.", "danger")
        return redirect(url_for("shared.detail", group_id=group_id))

    try:
        if split_type == "equal":
            raw_participants = request.form.getlist("participant_ids")
            if raw_participants:
                participant_ids = [
                    _parse_int(pid, "participant") for pid in raw_participants
                ]
            else:
                # Default to all members when no explicit selection checkboxes are sent
                participant_ids = [m["id"] for m in members]

            if any(pid not in member_id_set for pid in participant_ids):
                raise ValueError("One or more selected participants are not in this group.")
            splits = shared_service.compute_equal_splits(amount, participant_ids)
        else:
            raw_shares_map = {}
            for member in members:
                mid = member["id"]
                val = request.form.get(f"custom_share_{mid}")
                if val is not None and str(val).strip() != "":
                    raw_shares_map[mid] = val
            splits = shared_service.validate_custom_splits(amount, raw_shares_map)
            if any(mid not in member_id_set for mid, _ in splits):
                raise ValueError("One or more split members are not in this group.")
    except ValueError as exc:
        flash(str(exc), "danger")
        return redirect(url_for("shared.detail", group_id=group_id))

    shared_model.create_group_expense(
        group_id=group_id,
        paid_by_member_id=paid_by_member_id,
        description=description,
        category=category,
        amount=amount,
        split_type=split_type,
        expense_date=expense_date,
        splits=splits,
    )
    audit_model.log_event(
        user_id,
        "shared.expense_added",
        f"Added '{description}' ({amount:.2f}, {split_type}) in group #{group_id}",
    )
    flash(f"Shared expense '{description}' added!", "success")
    return redirect(url_for("shared.detail", group_id=group_id))


@shared_bp.route("/<int:group_id>/settlements", methods=["POST"])
@login_required
def add_settlement(group_id):
    """Record a settlement payment between two members of this group."""
    user_id = session["user_id"]
    _require_group_access(group_id, user_id)

    members = shared_model.list_members(group_id)
    member_id_set = {m["id"] for m in members}
    note = (request.form.get("note") or "").strip()[:255]

    try:
        from_member_id = _parse_int(request.form.get("from_member_id"), "payer")
        to_member_id = _parse_int(request.form.get("to_member_id"), "recipient")
        amount = _parse_positive_amount(request.form.get("amount"), "Settlement amount")
        settled_date = _parse_iso_date(
            request.form.get("settled_date"), fallback=date.today()
        )
    except ValueError as exc:
        flash(str(exc), "danger")
        return redirect(url_for("shared.detail", group_id=group_id))

    if from_member_id not in member_id_set or to_member_id not in member_id_set:
        flash("Both members must belong to this group.", "danger")
        return redirect(url_for("shared.detail", group_id=group_id))
    if from_member_id == to_member_id:
        flash("Payer and recipient must be different members.", "danger")
        return redirect(url_for("shared.detail", group_id=group_id))

    shared_model.record_settlement(
        group_id=group_id,
        from_member_id=from_member_id,
        to_member_id=to_member_id,
        amount=amount,
        settled_date=settled_date,
        note=note,
    )
    audit_model.log_event(
        user_id,
        "shared.settlement_recorded",
        f"Recorded settlement of {amount:.2f} in group #{group_id}",
    )
    flash("Settlement recorded!", "success")
    return redirect(url_for("shared.detail", group_id=group_id))


@shared_bp.route(
    "/<int:group_id>/expenses/<int:expense_id>/delete", methods=["POST"]
)
@login_required
def delete_expense(group_id, expense_id):
    """Delete a shared expense belonging to this group."""
    user_id = session["user_id"]
    _require_group_access(group_id, user_id)

    deleted = shared_model.delete_group_expense(expense_id, group_id)
    if not deleted:
        abort(404)

    audit_model.log_event(
        user_id,
        "shared.expense_deleted",
        f"Deleted expense #{expense_id} from group #{group_id}",
    )
    flash("Shared expense removed.", "info")
    return redirect(url_for("shared.detail", group_id=group_id))


@shared_bp.route("/<int:group_id>/delete", methods=["POST"])
@login_required
def delete_group(group_id):
    """Delete a shared expense group (creator only)."""
    user_id = session["user_id"]
    group = shared_model.get_group_by_id(group_id)
    if not group:
        abort(404)
    if group["created_by"] != user_id:
        abort(403)

    deleted = shared_model.delete_group(group_id, user_id)
    if not deleted:
        abort(403)

    audit_model.log_event(
        user_id,
        "shared.group_deleted",
        f"Deleted shared group '{group.get('name', '')}' (#{group_id})",
    )
    flash(f"Group '{group['name']}' deleted.", "info")
    return redirect(url_for("shared.index"))
