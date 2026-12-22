"""Expense transfer routes: CSV/JSON export, CSV import, and printable report."""

import calendar
from datetime import date
from flask import (
    Blueprint,
    Response,
    flash,
    render_template,
    request,
    session,
)
from app.constants import CATEGORY_COLORS, MONTH_NAMES
from app.decorators import login_required
from app.models import audit_model, income_model, transaction_model
from app.services import export_service

transfer_bp = Blueprint("transfer", __name__, url_prefix="/expenses")


def _extract_total(value):
    """Normalize dict or scalar aggregate query results into a float."""
    if isinstance(value, dict):
        return round(float(value.get("total") or 0), 2)
    return round(float(value or 0), 2)


def _fetch_filtered_transactions(user_id):
    """Fetch user transactions matching active query-string filter parameters."""
    month = request.args.get("month", type=int)
    year = request.args.get("year", type=int)
    category = request.args.get("category", default="", type=str).strip() or None
    search = request.args.get("q", default="", type=str).strip() or None
    sort_by = request.args.get("sort", default="date_desc", type=str)
    return transaction_model.list_transactions(
        user_id=user_id,
        month=month,
        year=year,
        category=category,
        search=search,
        sort_by=sort_by,
        limit=10000,
        offset=0,
    )


@transfer_bp.route("/export/csv")
@login_required
def export_csv():
    """Download filtered expenses for the logged-in user as a CSV file."""
    user_id = session["user_id"]
    transactions = _fetch_filtered_transactions(user_id)
    csv_payload = export_service.build_csv_export(transactions)
    filename = f"expenses_export_{date.today().strftime('%Y%m%d')}.csv"

    audit_model.log_event(
        user_id,
        "expenses.exported_csv",
        f"Exported {len(transactions)} expense(s) to CSV",
    )
    return Response(
        csv_payload,
        mimetype="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@transfer_bp.route("/export/json")
@login_required
def export_json():
    """Download filtered expenses for the logged-in user as a JSON backup."""
    user_id = session["user_id"]
    transactions = _fetch_filtered_transactions(user_id)
    json_payload = export_service.build_json_export(transactions)
    filename = f"expenses_backup_{date.today().strftime('%Y%m%d')}.json"

    audit_model.log_event(
        user_id,
        "expenses.exported_json",
        f"Exported {len(transactions)} expense(s) to JSON",
    )
    return Response(
        json_payload,
        mimetype="application/json; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@transfer_bp.route("/import", methods=["GET", "POST"])
@login_required
def import_csv():
    """Render CSV import page and bulk-import validated expense rows."""
    if request.method == "GET":
        return render_template("expenses/import.html")

    user_id = session["user_id"]
    uploaded = request.files.get("csv_file") or request.files.get("file")
    if not uploaded or not uploaded.filename:
        flash("Please choose a CSV file to upload.", "warning")
        return render_template("expenses/import.html"), 400

    if not uploaded.filename.lower().endswith(".csv"):
        flash("Only .csv files are supported for bulk import.", "danger")
        return render_template("expenses/import.html"), 400

    parsed = export_service.parse_csv_import(uploaded.stream)
    if isinstance(parsed, tuple) and len(parsed) == 2:
        valid_rows, errors = parsed
    else:
        valid_rows = parsed.get("rows", []) if isinstance(parsed, dict) else []
        errors = parsed.get("errors", []) if isinstance(parsed, dict) else []

    imported_count = 0
    for row in valid_rows:
        transaction_model.create_transaction(
            user_id=user_id,
            amount=row["amount"],
            category=row["category"],
            description=row["description"],
            transaction_date=row["transaction_date"],
        )
        imported_count += 1

    audit_model.log_event(
        user_id,
        "expenses.imported_csv",
        f"Imported {imported_count} expense(s) with {len(errors)} error(s)",
    )
    if imported_count > 0:
        flash(
            f"Successfully imported {imported_count} expense(s)"
            + (f" ({len(errors)} row(s) skipped)." if errors else "."),
            "success",
        )
    elif errors:
        flash(f"No rows imported. {len(errors)} error(s) found.", "danger")
    else:
        flash("The uploaded CSV file contained no expense rows.", "info")

    import_result = {
        "imported": imported_count,
        "skipped": len(errors),
        "errors": errors,
    }
    return render_template(
        "expenses/import.html",
        import_result=import_result,
        imported_count=imported_count,
        errors=errors,
        error_count=len(errors),
    )


@transfer_bp.route("/report")
@login_required
def report():
    """Render a printable monthly financial statement for the selected period."""
    user_id = session["user_id"]
    today = date.today()
    selected_year = request.args.get("year", default=today.year, type=int)
    selected_month = request.args.get("month", default=today.month, type=int)

    if not selected_year or selected_year < 1900 or selected_year > 2100:
        selected_year = today.year
    if not selected_month or selected_month < 1 or selected_month > 12:
        selected_month = today.month

    available_years = transaction_model.get_available_years(user_id)
    if today.year not in available_years:
        available_years.insert(0, today.year)
    if selected_year not in available_years:
        available_years.insert(0, selected_year)
    available_years = sorted(set(available_years), reverse=True)

    transactions = transaction_model.list_transactions(
        user_id=user_id,
        month=selected_month,
        year=selected_year,
        sort_by="date_asc",
        limit=5000,
        offset=0,
    )
    expense_stats = transaction_model.get_period_total(
        user_id, selected_year, selected_month
    )
    total_expenses = _extract_total(expense_stats)
    tx_count = int(
        expense_stats.get("tx_count", len(transactions))
        if isinstance(expense_stats, dict)
        else len(transactions)
    )
    avg_expense = round(total_expenses / tx_count, 2) if tx_count > 0 else 0.0

    total_income = _extract_total(
        income_model.get_period_income_total(user_id, selected_year, selected_month)
    )
    net_cashflow = round(total_income - total_expenses, 2)
    savings_rate = (
        round((net_cashflow / total_income) * 100.0, 1) if total_income > 0 else 0.0
    )

    raw_categories = transaction_model.get_category_totals(
        user_id, year=selected_year, month=selected_month
    )
    category_summary = []
    for row in raw_categories:
        cat_total = round(float(row.get("total") or 0), 2)
        share_pct = (
            round((cat_total / total_expenses) * 100.0, 1)
            if total_expenses > 0
            else 0.0
        )
        category_summary.append(
            {
                "category": row["category"],
                "total": cat_total,
                "tx_count": int(row.get("tx_count") or 0),
                "share_pct": share_pct,
                "color": CATEGORY_COLORS.get(row["category"], "#64748b"),
            }
        )

    kpis = {
        "total_expenses": total_expenses,
        "tx_count": tx_count,
        "avg_expense": avg_expense,
        "total_income": total_income,
        "net_cashflow": net_cashflow,
        "savings_rate": savings_rate,
        "top_category": category_summary[0]["category"] if category_summary else None,
        "top_category_amount": (
            category_summary[0]["total"] if category_summary else 0.0
        ),
    }

    return render_template(
        "expenses/report.html",
        selected_year=selected_year,
        selected_month=selected_month,
        selected_month_name=calendar.month_name[selected_month],
        available_years=available_years,
        months=MONTH_NAMES,
        kpis=kpis,
        category_summary=category_summary,
        transactions=transactions,
        generated_on=today,
    )
