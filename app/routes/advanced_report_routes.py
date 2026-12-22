"""Excel (.xlsx) and PDF (.pdf) expense export routes honoring active filters."""

import calendar
from datetime import date, datetime
from decimal import Decimal
from flask import (
    Blueprint,
    Response,
    current_app,
    request,
    session,
)
from app.decorators import login_required
from app.models import audit_model, transaction_model
from app.services import advanced_export_service

adv_report_bp = Blueprint("adv_report", __name__, url_prefix="/expenses")


def _parse_iso_date(raw_val):
    if not raw_val:
        return None
    try:
        return datetime.strptime(str(raw_val).strip()[:10], "%Y-%m-%d").date()
    except ValueError:
        return None


def _row_date(value):
    if isinstance(value, date):
        return value
    return _parse_iso_date(value)


def _fetch_filtered_transactions(user_id):
    """Fetch user transactions matching q/month/year/category/start_date/end_date."""
    month = request.args.get("month", type=int)
    year = request.args.get("year", type=int)
    category = request.args.get("category", default="", type=str).strip() or None
    search = request.args.get("q", default="", type=str).strip() or None
    sort_by = request.args.get("sort", default="date_desc", type=str)
    start_date = _parse_iso_date(request.args.get("start_date"))
    end_date = _parse_iso_date(request.args.get("end_date"))

    rows = transaction_model.list_transactions(
        user_id=user_id,
        month=month,
        year=year,
        category=category,
        search=search,
        sort_by=sort_by,
        limit=10000,
        offset=0,
    )

    if start_date or end_date:
        filtered = []
        for row in rows:
            tx_dt = _row_date(row.get("transaction_date"))
            if tx_dt is None:
                continue
            if start_date and tx_dt < start_date:
                continue
            if end_date and tx_dt > end_date:
                continue
            filtered.append(row)
        rows = filtered

    parts = []
    if start_date or end_date:
        s_txt = start_date.isoformat() if start_date else "Start"
        e_txt = end_date.isoformat() if end_date else "Latest"
        parts.append(f"{s_txt} to {e_txt}")
    elif month and year:
        if 1 <= month <= 12:
            parts.append(f"{calendar.month_name[month]} {year}")
    elif year:
        parts.append(str(year))
    elif month and 1 <= month <= 12:
        parts.append(calendar.month_name[month])

    if category:
        parts.append(f"Category: {category}")
    if search:
        parts.append(f"Search: {search}")

    total_amount = sum(
        (Decimal(str(tx.get("amount", 0))).quantize(Decimal("0.01")) for tx in rows),
        Decimal("0.00"),
    )
    summary = {
        "period": " | ".join(parts) if parts else "All Transactions",
        "tx_count": len(rows),
        "total_amount": float(total_amount),
    }
    return rows, summary


@adv_report_bp.route("/export/xlsx")
@login_required
def export_xlsx():
    """Download filtered expenses for the logged-in user as an Excel (.xlsx) file."""
    user_id = session["user_id"]
    transactions, summary = _fetch_filtered_transactions(user_id)
    xlsx_bytes = advanced_export_service.build_xlsx_export(
        transactions,
        summary=summary,
        title="Personal Expense Report",
    )
    filename = f"expenses_export_{date.today().strftime('%Y%m%d')}.xlsx"

    audit_model.log_event(
        user_id,
        "expenses.exported_xlsx",
        f"Exported {len(transactions)} expense(s) to Excel (.xlsx)",
    )
    return Response(
        xlsx_bytes,
        mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@adv_report_bp.route("/export/pdf")
@login_required
def export_pdf():
    """Download filtered expenses for the logged-in user as a PDF (.pdf) report."""
    user_id = session["user_id"]
    transactions, summary = _fetch_filtered_transactions(user_id)
    currency_symbol = (
        session.get("currency_symbol")
        or current_app.config.get("CURRENCY_SYMBOL", "₹")
    )
    pdf_bytes = advanced_export_service.build_pdf_export(
        transactions,
        summary=summary,
        title="Personal Expense Report",
        currency_symbol=currency_symbol,
    )
    filename = f"expenses_report_{date.today().strftime('%Y%m%d')}.pdf"

    audit_model.log_event(
        user_id,
        "expenses.exported_pdf",
        f"Exported {len(transactions)} expense(s) to PDF (.pdf)",
    )
    return Response(
        pdf_bytes,
        mimetype="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )
