"""Lend & Borrow routes: list, add, settle, and remove."""

from flask import Blueprint, abort, flash, redirect, render_template, session, url_for
from app.decorators import login_required
from app.forms.debt_forms import DebtForm, SettleForm
from app.models import audit_model
from app.services import lend_service

debt_bp = Blueprint("debts", __name__, url_prefix="/lend-borrow")


def _render(user_id, form, status=200):
    people = lend_service.get_people(user_id)
    return (
        render_template(
            "debts/index.html",
            form=form,
            totals=lend_service.get_totals(people),
            open_people=[p for p in people if p["balance"] != 0],
            settled_people=[p for p in people if p["balance"] == 0],
        ),
        status,
    )


@debt_bp.route("")
@login_required
def index():
    """Show who owes the user and whom the user owes."""
    return _render(session["user_id"], DebtForm())


@debt_bp.route("/add", methods=["POST"])
@login_required
def add():
    """Record money lent or borrowed."""
    user_id = session["user_id"]
    form = DebtForm()
    if not form.validate_on_submit():
        flash("Please correct the errors below.", "danger")
        return _render(user_id, form, 400)

    lend_service.add_entry(
        user_id,
        form.person_name.data,
        form.kind.data,
        form.amount.data,
        form.note.data,
        form.entry_date.data,
    )
    name = lend_service.clean_name(form.person_name.data)
    verb = "Lent to" if form.kind.data == lend_service.LENT else "Borrowed from"
    audit_model.log_event(
        user_id, f"debt.{form.kind.data}", f"{verb} {name}: {form.amount.data:,.2f}"
    )
    flash(f"Saved. {verb} {name}: {form.amount.data:,.2f}", "success")
    return redirect(url_for("debts.index"))


@debt_bp.route("/settle", methods=["POST"])
@login_required
def settle():
    """Record that money was returned, in full or in part."""
    user_id = session["user_id"]
    form = SettleForm()
    if not form.validate_on_submit():
        flash("Please enter a valid amount to settle.", "danger")
        return redirect(url_for("debts.index"))
    try:
        result = lend_service.settle(user_id, form.person_name.data, form.amount.data)
    except ValueError as exc:
        flash(str(exc), "danger")
        return redirect(url_for("debts.index"))

    audit_model.log_event(
        user_id, f"debt.{result['kind']}", f"{result['name']}: {result['amount']:,.2f}"
    )
    if result["remaining"] == 0:
        flash(f"All settled with {result['name']}.", "success")
    else:
        flash(f"Saved. {result['remaining']:,.2f} still left with {result['name']}.", "success")
    return redirect(url_for("debts.index"))


@debt_bp.route("/<int:entry_id>/delete", methods=["POST"])
@login_required
def delete(entry_id):
    """Remove an entry that was added by mistake."""
    user_id = session["user_id"]
    try:
        entry = lend_service.remove_entry(user_id, entry_id)
    except ValueError as exc:
        flash(str(exc), "danger")
        return redirect(url_for("debts.index"))
    if entry is None:
        abort(404)
    audit_model.log_event(
        user_id, "debt.removed", f"{entry['person_name']}: {float(entry['amount']):,.2f}"
    )
    flash("Entry removed.", "info")
    return redirect(url_for("debts.index"))
