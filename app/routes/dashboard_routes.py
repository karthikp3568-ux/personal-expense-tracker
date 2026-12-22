"""Dashboard route displaying live KPI summaries and spending overviews."""

from flask import Blueprint, render_template, session
from app.decorators import login_required
from app.services import analytics_service

dashboard_bp = Blueprint("dashboard", __name__)


@dashboard_bp.route("/dashboard")
@login_required
def index():
    """Render the user's financial dashboard backed by live MySQL queries."""
    data = analytics_service.get_dashboard_data(session["user_id"])
    return render_template("dashboard/index.html", data=data)
