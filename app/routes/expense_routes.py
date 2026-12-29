"""Expense CRUD routes: add, history (filter/search/sort/paginate), edit, delete."""

from flask import (
    Blueprint,
    abort,
    current_app,
    flash,
    redirect,
    render_template,
    request,
    session,
    url_for,
)
from app.constants import CATEGORIES, MONTH_NAMES, SORT_LABELS
from app.decorators import is_safe_redirect_target, login_required
from app.forms.expense_forms import ExpenseForm
from app.services import bank_message_service, expense_service

expense_bp = Blueprint("expenses", __name__, url_prefix="/expenses")


def _parse_extra_rows():
    """Parse and validate optional extra expense rows submitted from /expenses/add."""
    from datetime import date as dt_date
    from decimal import Decimal, InvalidOperation

    amounts = request.form.getlist("extra_amount")
    categories = request.form.getlist("extra_category")
    descriptions = request.form.getlist("extra_description")
    dates = request.form.getlist("extra_date")

    row_count = max(len(amounts), len(categories), len(descriptions), len(dates))
    valid_rows = []
    submitted_rows = []
    errors = []

    for idx in range(row_count):
        raw_amount = (amounts[idx] if idx < len(amounts) else "").strip()
        raw_cat = (categories[idx] if idx < len(categories) else "").strip()
        raw_desc = (descriptions[idx] if idx < len(descriptions) else "").strip()
        raw_date = (dates[idx] if idx < len(dates) else "").strip()

        # Skip totally blank extra rows gracefully
        if not raw_amount and not raw_desc:
            continue

        row_num = idx + 2
        submitted_rows.append(
            {
                "amount": raw_amount,
                "category": raw_cat or CATEGORIES[0],
                "description": raw_desc,
                "transaction_date": raw_date or dt_date.today().isoformat(),
            }
        )

        row_errors = []
        parsed_amount = None
        try:
            parsed_amount = Decimal(raw_amount).quantize(Decimal("0.01"))
            if parsed_amount <= 0:
                row_errors.append("amount must be greater than zero")
        except (InvalidOperation, ValueError):
            row_errors.append("enter a valid positive amount")

        if raw_cat not in CATEGORIES:
            row_errors.append("select an approved category")

        if len(raw_desc) < 2 or len(raw_desc) > 255:
            row_errors.append("description must be 2–255 characters")

        parsed_date = None
        try:
            parsed_date = dt_date.fromisoformat(raw_date)
        except ValueError:
            row_errors.append("select a valid date")

        if row_errors:
            errors.append(f"Expense #{row_num}: {', '.join(row_errors)}.")
        else:
            valid_rows.append(
                {
                    "amount": parsed_amount,
                    "category": raw_cat,
                    "description": raw_desc,
                    "transaction_date": parsed_date,
                }
            )

    return valid_rows, submitted_rows, errors


@expense_bp.route("/add", methods=["GET", "POST"])
@login_required
def add():
    """Create one or multiple expense records for the currently logged-in user."""
    form = ExpenseForm()
    extra_rows = []
    if request.method == "POST":
        extra_valid, extra_rows, extra_errors = _parse_extra_rows()
        if len(extra_rows) > 24:
            flash("You can add up to 25 expenses at a time.", "danger")
            return (
                render_template(
                    "expenses/add.html",
                    form=form,
                    categories=CATEGORIES,
                    extra_rows=extra_rows[:24],
                ),
                400,
            )

        primary_ok = form.validate_on_submit()
        if primary_ok and not extra_errors:
            try:
                user_id = session["user_id"]
                all_items = [
                    {
                        "amount": form.amount.data,
                        "category": form.category.data,
                        "description": form.description.data,
                        "transaction_date": form.transaction_date.data,
                    }
                ] + extra_valid
                for item in all_items:
                    expense_service.add_expense(
                        user_id=user_id,
                        amount=item["amount"],
                        category=item["category"],
                        description=item["description"],
                        transaction_date=item["transaction_date"],
                    )
                count = len(all_items)
                if count == 1:
                    flash("Expense added successfully!", "success")
                else:
                    from app.models import audit_model

                    audit_model.log_event(
                        user_id,
                        "expenses.batch_added",
                        f"Added {count} expenses in one batch",
                    )
                    flash(f"Added {count} expenses successfully!", "success")
                return redirect(url_for("dashboard.index"))
            except ValueError as exc:
                flash(str(exc), "danger")
                return (
                    render_template(
                        "expenses/add.html",
                        form=form,
                        categories=CATEGORIES,
                        extra_rows=extra_rows,
                    ),
                    400,
                )

        for err_msg in extra_errors:
            flash(err_msg, "danger")
        return (
            render_template(
                "expenses/add.html",
                form=form,
                categories=CATEGORIES,
                extra_rows=extra_rows,
            ),
            400,
        )

    return render_template(
        "expenses/add.html",
        form=form,
        categories=CATEGORIES,
        extra_rows=extra_rows,
    )


@expense_bp.route("/history")
@login_required
def history():
    """Display filtered, searched, sorted, and paginated expense history."""
    month = request.args.get("month", type=int)
    year = request.args.get("year", type=int)
    category = request.args.get("category", default="", type=str)
    search = request.args.get("q", default="", type=str)
    sort_by = request.args.get("sort", default="date_desc", type=str)
    page = request.args.get("page", default=1, type=int)

    per_page = current_app.config.get("EXPENSES_PER_PAGE", 10)
    result = expense_service.get_expense_history(
        user_id=session["user_id"],
        month=month,
        year=year,
        category=category,
        search=search,
        sort_by=sort_by,
        page=page,
        per_page=per_page,
    )

    return render_template(
        "expenses/history.html",
        result=result,
        categories=CATEGORIES,
        months=MONTH_NAMES,
        sort_options=SORT_LABELS,
    )


@expense_bp.route("/<int:transaction_id>/edit", methods=["GET", "POST"])
@login_required
def edit(transaction_id):
    """Edit an existing expense strictly owned by the logged-in user."""
    user_id = session["user_id"]
    expense = expense_service.get_user_expense(transaction_id, user_id)
    if not expense:
        abort(404)

    form = ExpenseForm()
    if request.method == "GET":
        form.amount.data = expense["amount"]
        form.category.data = expense["category"]
        form.description.data = expense["description"]
        form.transaction_date.data = expense["transaction_date"]
        return render_template("expenses/edit.html", form=form, expense=expense)

    if form.validate_on_submit():
        try:
            updated = expense_service.update_user_expense(
                transaction_id=transaction_id,
                user_id=user_id,
                amount=form.amount.data,
                category=form.category.data,
                description=form.description.data,
                transaction_date=form.transaction_date.data,
            )
            if not updated:
                abort(404)
            if form.category.data != expense["category"]:
                bank_message_service.learn_from_edit(
                    user_id, transaction_id, form.category.data
                )
            flash("Expense updated successfully!", "success")
            return redirect(url_for("expenses.history"))
        except ValueError as exc:
            flash(str(exc), "danger")
            return render_template("expenses/edit.html", form=form, expense=expense), 400

    return render_template("expenses/edit.html", form=form, expense=expense), 400


@expense_bp.route("/<int:transaction_id>/delete", methods=["POST"])
@login_required
def delete(transaction_id):
    """Delete an expense strictly owned by the logged-in user."""
    deleted = expense_service.delete_user_expense(transaction_id, session["user_id"])
    if not deleted:
        abort(404)

    flash("Expense deleted successfully.", "info")
    next_url = request.form.get("next")
    if is_safe_redirect_target(next_url):
        return redirect(next_url)
    return redirect(url_for("expenses.history"))
