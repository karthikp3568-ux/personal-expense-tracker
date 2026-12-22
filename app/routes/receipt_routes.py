"""Receipt scanning upload, honest OCR preview, and confirmed expense import routes."""

from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from flask import (
    Blueprint,
    flash,
    redirect,
    render_template,
    request,
    session,
    url_for,
)
from app.constants import CATEGORIES
from app.decorators import login_required
from app.models import audit_model, transaction_model
from app.services import receipt_service

receipt_bp = Blueprint("receipts", __name__, url_prefix="/receipts")


@receipt_bp.route("/scan", methods=["GET", "POST"])
@login_required
def scan():
    """Upload and validate a receipt image, then present an editable review form."""
    today_iso = date.today().isoformat()
    if request.method == "GET":
        return render_template(
            "receipts/scan.html",
            categories=CATEGORIES,
            today_iso=today_iso,
            scan_result=None,
            form_data=None,
        )

    uploaded = (
        request.files.get("receipt")
        or request.files.get("receipt_image")
        or request.files.get("file")
    )
    result = receipt_service.extract_receipt_data(uploaded)

    if not result.get("ok"):
        flash(result.get("error") or "Could not process receipt image.", "danger")
        return (
            render_template(
                "receipts/scan.html",
                categories=CATEGORIES,
                today_iso=today_iso,
                scan_result=None,
                form_data=None,
            ),
            400,
        )

    if result.get("ocr_available"):
        flash("Receipt scanned successfully! Please review the extracted details below.", "success")
    else:
        flash(
            "Receipt image validated. Please confirm or enter the details below before saving.",
            "warning",
        )

    form_data = {
        "merchant": result.get("merchant", ""),
        "amount": result.get("amount", ""),
        "category": result.get("category", "Miscellaneous"),
        "transaction_date": result.get("transaction_date") or today_iso,
        "description": result.get("description") or result.get("merchant", ""),
    }
    return render_template(
        "receipts/scan.html",
        categories=CATEGORIES,
        today_iso=today_iso,
        scan_result=result,
        form_data=form_data,
    )


@receipt_bp.route("/confirm", methods=["POST"])
@login_required
def confirm():
    """Strictly validate reviewed receipt fields and save a real transaction."""
    user_id = session["user_id"]
    today_iso = date.today().isoformat()

    merchant = (request.form.get("merchant") or "").strip()
    raw_amount = (request.form.get("amount") or "").replace(",", "").strip()
    category = (request.form.get("category") or "").strip()
    raw_date = (request.form.get("transaction_date") or "").strip()
    description = (request.form.get("description") or "").strip()

    form_data = {
        "merchant": merchant,
        "amount": request.form.get("amount", "").strip(),
        "category": category or "Miscellaneous",
        "transaction_date": raw_date or today_iso,
        "description": description,
    }
    errors = []

    if merchant and len(merchant) > 120:
        errors.append("Merchant name must be 120 characters or fewer.")

    # Validate amount
    parsed_amount = None
    try:
        parsed_amount = Decimal(raw_amount).quantize(Decimal("0.01"))
        if parsed_amount <= 0:
            errors.append("Amount must be greater than zero.")
        elif parsed_amount > Decimal("9999999999.99"):
            errors.append("Amount exceeds maximum allowed value.")
    except (InvalidOperation, ValueError):
        errors.append("Please enter a valid positive amount (e.g., 450.00).")

    # Validate category against allow-list
    if category not in CATEGORIES:
        errors.append("Please select a valid expense category.")

    # Validate ISO transaction date
    parsed_date = None
    try:
        parsed_date = datetime.strptime(raw_date, "%Y-%m-%d").date()
    except ValueError:
        errors.append("Please enter a valid date in YYYY-MM-DD format.")

    # Build final description cleanly
    final_description = description or merchant
    if not final_description:
        errors.append("Please provide a merchant name or description.")
    elif len(final_description) > 255:
        errors.append("Description must be 255 characters or fewer.")

    if errors:
        for err in errors:
            flash(err, "danger")
        return (
            render_template(
                "receipts/scan.html",
                categories=CATEGORIES,
                today_iso=today_iso,
                scan_result=None,
                form_data=form_data,
            ),
            400,
        )

    tx_id = transaction_model.create_transaction(
        user_id=user_id,
        amount=parsed_amount,
        category=category,
        description=final_description,
        transaction_date=parsed_date,
    )
    audit_model.log_event(
        user_id,
        "receipt.imported",
        f"Imported receipt expense #{tx_id} ({category}, {parsed_amount:.2f}): {final_description[:120]}",
    )
    flash("Receipt expense saved to your history!", "success")
    return redirect(url_for("expenses.history"))
