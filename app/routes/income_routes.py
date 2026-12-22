"""Income tracking routes: overview, cashflow comparison, create, and delete."""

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
from app.constants import INCOME_ICONS, MONTH_NAMES
from app.decorators import login_required
from app.forms.fintech_forms import IncomeForm
from app.models import audit_model, income_model, transaction_model

income_bp = Blueprint("income", __name__, url_prefix="/income")

SHORT_MONTHS = [name[:3] for _, name in MONTH_NAMES]

SOURCE_COLORS = {
    "Salary": "#2563eb",
    "Freelance": "#0d9488",
    "Investment": "#7c3aed",
    "Gift": "#ec4899",
    "Refund": "#f97316",
    "Other": "#64748b",
}


def _extract_total(value):
    """Normalize dict or scalar aggregate query results into a float."""
    if isinstance(value, dict):
        return round(float(value.get("total") or 0), 2)
    return round(float(value or 0), 2)


def _monthly_series(rows):
    """Build a 12-element Jan..Dec float list from monthly aggregate rows."""
    totals = [0.0] * 12
    for row in rows or []:
        month_val = row.get("tx_month") or row.get("inc_month") or row.get("month")
        if month_val is None:
            continue
        idx = int(month_val) - 1
        if 0 <= idx < 12:
            totals[idx] = round(float(row.get("total") or 0), 2)
    return totals


def _build_income_context(user_id, form):
    """Gather income entries, savings summary, and Chart.js datasets."""
    today = date.today()
    entries = income_model.list_income(user_id, limit=100)

    month_income = _extract_total(
        income_model.get_period_income_total(user_id, today.year, today.month)
    )
    year_income = _extract_total(
        income_model.get_period_income_total(user_id, today.year)
    )
    lifetime_row = income_model.get_lifetime_income(user_id)
    lifetime_income = round(
        float((lifetime_row or {}).get("total_income") or 0), 2
    )
    month_expense = _extract_total(
        transaction_model.get_period_total(user_id, today.year, today.month)
    )
    net_savings = round(month_income - month_expense, 2)
    savings_rate = (
        round((net_savings / month_income) * 100.0, 1) if month_income > 0 else 0.0
    )

    source_rows = income_model.get_source_totals(user_id, year=today.year)
    source_labels = [row["source"] for row in source_rows]
    source_values = [round(float(row.get("total") or 0), 2) for row in source_rows]
    source_colors = [SOURCE_COLORS.get(label, "#64748b") for label in source_labels]

    income_monthly = _monthly_series(
        income_model.get_monthly_income_totals(user_id, today.year)
    )
    expense_monthly = _monthly_series(
        transaction_model.get_monthly_totals(user_id, today.year)
    )
    net_monthly = [
        round(inc - exp, 2) for inc, exp in zip(income_monthly, expense_monthly)
    ]

    summary = {
        "month_label": today.strftime("%B %Y"),
        "month_income": month_income,
        "year_income": year_income,
        "lifetime_income": lifetime_income,
        "month_expense": month_expense,
        "net_savings": net_savings,
        "savings_rate": savings_rate,
        "entry_count": len(entries),
    }

    return {
        "entries": entries,
        "form": form,
        "summary": summary,
        "source_chart": {
            "labels": source_labels,
            "values": source_values,
            "colors": source_colors,
        },
        "monthly_comparison": {
            "labels": SHORT_MONTHS,
            "income_values": income_monthly,
            "expense_values": expense_monthly,
            "net_values": net_monthly,
            "year": today.year,
        },
        "income_icons": INCOME_ICONS,
    }


@income_bp.route("", methods=["GET"])
@login_required
def index():
    """Render income ledger, savings KPIs, source breakdown, and cashflow charts."""
    context = _build_income_context(session["user_id"], IncomeForm())
    return render_template("income/index.html", **context)


@income_bp.route("", methods=["POST"])
@login_required
def add():
    """Create a new income record for the logged-in user."""
    user_id = session["user_id"]
    form = IncomeForm()
    if form.validate_on_submit():
        description = (form.description.data or "").strip()
        income_model.create_income(
            user_id=user_id,
            amount=form.amount.data,
            source=form.source.data,
            description=description,
            income_date=form.income_date.data,
        )
        audit_model.log_event(
            user_id,
            "income.added",
            f"Added {form.source.data} income: {float(form.amount.data):.2f}",
        )
        flash("Income entry recorded successfully!", "success")
        return redirect(url_for("income.index"))

    context = _build_income_context(user_id, form)
    flash("Please correct the errors in the income form.", "danger")
    return render_template("income/index.html", **context), 400


@income_bp.route("/<int:income_id>/delete", methods=["POST"])
@login_required
def delete(income_id):
    """Delete an income entry strictly owned by the logged-in user."""
    user_id = session["user_id"]
    existing = income_model.get_income_by_id(income_id, user_id)
    if not existing:
        abort(404)

    deleted = income_model.delete_income(income_id, user_id)
    if not deleted:
        abort(404)

    audit_model.log_event(
        user_id,
        "income.deleted",
        f"Deleted income #{income_id} ({existing.get('source', 'unknown')})",
    )
    flash("Income entry deleted successfully.", "info")
    return redirect(url_for("income.index"))
