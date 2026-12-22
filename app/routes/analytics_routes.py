"""Expense analytics page and JSON chart data API routes."""

from datetime import date
from flask import Blueprint, jsonify, render_template, request, session
from app.constants import MONTH_NAMES
from app.decorators import login_required
from app.models import transaction_model
from app.services import analytics_service

analytics_bp = Blueprint("analytics", __name__, url_prefix="/analytics")


@analytics_bp.route("")
@login_required
def index():
    """Render the interactive analytics dashboard page."""
    user_id = session["user_id"]
    today = date.today()
    available_years = transaction_model.get_available_years(user_id)
    if today.year not in available_years:
        available_years.insert(0, today.year)
    available_years = sorted(set(available_years), reverse=True)

    selected_year = request.args.get("year", default=today.year, type=int)
    selected_month = request.args.get("month", default=today.month, type=int)

    payload = analytics_service.get_analytics_payload(
        user_id=user_id,
        year=selected_year,
        month=selected_month,
    )
    return render_template(
        "analytics/index.html",
        payload=payload,
        available_years=available_years,
        months=MONTH_NAMES,
    )


@analytics_bp.route("/api/summary")
@login_required
def api_summary():
    """Return aggregated MySQL chart datasets as JSON for Chart.js."""
    today = date.today()
    year = request.args.get("year", default=today.year, type=int)
    month = request.args.get("month", default=today.month, type=int)

    payload = analytics_service.get_analytics_payload(
        user_id=session["user_id"],
        year=year,
        month=month,
    )
    return jsonify(payload)
