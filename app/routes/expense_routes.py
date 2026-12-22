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
from app.decorators import login_required
from app.forms.expense_forms import ExpenseForm
from app.services import expense_service

expense_bp = Blueprint("expenses", __name__, url_prefix="/expenses")


@expense_bp.route("/add", methods=["GET", "POST"])
@login_required
def add():
    """Create a new expense record for the currently logged-in user."""
    form = ExpenseForm()
    if form.validate_on_submit():
        try:
            expense_service.add_expense(
                user_id=session["user_id"],
                amount=form.amount.data,
                category=form.category.data,
                description=form.description.data,
                transaction_date=form.transaction_date.data,
            )
            flash("Expense added successfully!", "success")
            return redirect(url_for("dashboard.index"))
        except ValueError as exc:
            flash(str(exc), "danger")
            return render_template("expenses/add.html", form=form), 400

    status = 400 if request.method == "POST" else 200
    return render_template("expenses/add.html", form=form), status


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
    if next_url and next_url.startswith("/") and not next_url.startswith("//"):
        return redirect(next_url)
    return redirect(url_for("expenses.history"))
