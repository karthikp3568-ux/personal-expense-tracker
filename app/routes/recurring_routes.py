"""Recurring bill routes: schedule, process into expenses, toggle, and delete."""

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
from app.forms.fintech_forms import RecurringForm
from app.models import audit_model, recurring_model, transaction_model

recurring_bp = Blueprint("recurring", __name__, url_prefix="/recurring")


def _to_date(value):
    """Convert a date or ISO date string into a datetime.date instance."""
    if isinstance(value, date):
        return value
    return date.fromisoformat(str(value)[:10])


def _advance_date(current_due, frequency):
    """Advance a recurring bill due date safely across month lengths and leap years."""
    return recurring_model.compute_next_due_date(current_due, frequency)


def _monthly_equivalent(amount, frequency):
    """Normalize a recurring bill amount into its estimated monthly commitment."""
    value = float(amount or 0)
    if frequency == "daily":
        return value * 30.0
    if frequency == "weekly":
        return value * (52.0 / 12.0)
    if frequency == "monthly":
        return value
    if frequency == "yearly":
        return value / 12.0
    return 0.0


def _build_recurring_context(user_id, form):
    """Load recurring bills along with due count and monthly commitment total."""
    today = date.today()
    raw_bills = recurring_model.list_recurring(user_id)
    bills = []
    due_count = 0
    monthly_commitment = 0.0

    for row in raw_bills:
        bill = dict(row)
        due_date = _to_date(bill["next_due_date"])
        is_active = bool(bill.get("is_active", True))
        is_overdue = is_active and due_date < today
        is_due = is_active and due_date <= today
        bill["is_active"] = is_active
        bill["is_overdue"] = is_overdue
        bill["is_due"] = is_due
        bill["next_due_date"] = due_date
        bill["monthly_equivalent"] = round(
            _monthly_equivalent(bill.get("amount"), bill.get("frequency")), 2
        )
        if is_due:
            due_count += 1
        if is_active:
            monthly_commitment += bill["monthly_equivalent"]
        bills.append(bill)

    return {
        "bills": bills,
        "due_count": due_count,
        "monthly_commitment": round(monthly_commitment, 2),
        "form": form,
        "today": today,
    }


def _process_single_bill(bill, user_id):
    """Post a recurring bill as an expense transaction and advance its due date."""
    due_date = _to_date(bill["next_due_date"])
    description = f"{bill['description']} (Recurring)"
    tx_id = transaction_model.create_transaction(
        user_id=user_id,
        amount=bill["amount"],
        category=bill["category"],
        description=description[:255],
        transaction_date=due_date,
    )
    new_due_date = _advance_date(due_date, bill["frequency"])
    recurring_model.advance_due_date(bill["id"], user_id, new_due_date)
    return tx_id, new_due_date


@recurring_bp.route("", methods=["GET"])
@login_required
def index():
    """Display scheduled recurring bills, due reminders, and monthly commitments."""
    context = _build_recurring_context(session["user_id"], RecurringForm())
    return render_template("recurring/index.html", **context)


@recurring_bp.route("", methods=["POST"])
@login_required
def add():
    """Create a new recurring bill schedule for the logged-in user."""
    user_id = session["user_id"]
    form = RecurringForm()
    if form.validate_on_submit():
        description = (form.description.data or "").strip()
        recurring_model.create_recurring(
            user_id=user_id,
            amount=form.amount.data,
            category=form.category.data,
            description=description,
            frequency=form.frequency.data,
            next_due_date=form.next_due_date.data,
        )
        audit_model.log_event(
            user_id,
            "recurring.created",
            f"Created {form.frequency.data} bill '{description}' ({float(form.amount.data):.2f})",
        )
        flash("Recurring bill scheduled successfully!", "success")
        return redirect(url_for("recurring.index"))

    context = _build_recurring_context(user_id, form)
    flash("Please correct the errors in the recurring bill form.", "danger")
    return render_template("recurring/index.html", **context), 400


@recurring_bp.route("/<int:bill_id>/process", methods=["POST"])
@login_required
def process(bill_id):
    """Record a single recurring bill as a real expense and advance its due date."""
    user_id = session["user_id"]
    bill = recurring_model.get_recurring_by_id(bill_id, user_id)
    if not bill:
        abort(404)

    tx_id, new_due_date = _process_single_bill(bill, user_id)
    audit_model.log_event(
        user_id,
        "recurring.processed",
        f"Processed bill #{bill_id} into expense #{tx_id}; next due {new_due_date.isoformat()}",
    )
    flash(
        f"Logged '{bill['description']}' as an expense. Next due {new_due_date.isoformat()}.",
        "success",
    )
    return redirect(url_for("recurring.index"))


@recurring_bp.route("/process-all", methods=["POST"])
@login_required
def process_all():
    """Process all active due recurring bills for the logged-in user."""
    user_id = session["user_id"]
    due_bills = recurring_model.get_due_recurring(user_id, up_to_date=date.today())
    if not due_bills:
        flash("No recurring bills are currently due.", "info")
        return redirect(url_for("recurring.index"))

    processed_count = 0
    for bill in due_bills:
        _process_single_bill(bill, user_id)
        processed_count += 1

    audit_model.log_event(
        user_id,
        "recurring.processed_all",
        f"Processed {processed_count} due recurring bill(s)",
    )
    flash(f"Processed {processed_count} due bill(s) into expenses.", "success")
    return redirect(url_for("recurring.index"))


@recurring_bp.route("/<int:bill_id>/toggle", methods=["POST"])
@login_required
def toggle(bill_id):
    """Toggle a recurring bill between active and paused states."""
    user_id = session["user_id"]
    bill = recurring_model.get_recurring_by_id(bill_id, user_id)
    if not bill:
        abort(404)

    updated = recurring_model.toggle_recurring(bill_id, user_id)
    if not updated:
        abort(404)

    new_state = "paused" if bill.get("is_active") else "resumed"
    audit_model.log_event(
        user_id,
        "recurring.toggled",
        f"Recurring bill #{bill_id} {new_state}",
    )
    flash(f"Recurring bill '{bill['description']}' {new_state}.", "info")
    return redirect(url_for("recurring.index"))


@recurring_bp.route("/<int:bill_id>/delete", methods=["POST"])
@login_required
def delete(bill_id):
    """Delete a recurring bill strictly owned by the logged-in user."""
    user_id = session["user_id"]
    bill = recurring_model.get_recurring_by_id(bill_id, user_id)
    if not bill:
        abort(404)

    deleted = recurring_model.delete_recurring(bill_id, user_id)
    if not deleted:
        abort(404)

    audit_model.log_event(
        user_id,
        "recurring.deleted",
        f"Deleted recurring bill #{bill_id} ({bill.get('description', 'unknown')})",
    )
    flash("Recurring bill deleted successfully.", "info")
    return redirect(url_for("recurring.index"))
