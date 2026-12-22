"""Spending intelligence page and JSON API routes."""

from flask import Blueprint, jsonify, render_template, session
from app.decorators import login_required
from app.services import intelligence_service

insights_bp = Blueprint("insights", __name__, url_prefix="/insights")


@insights_bp.route("")
@login_required
def index():
    """Render the financial intelligence, health score, and insights page."""
    intel = intelligence_service.compute_intelligence(session["user_id"])
    return render_template("insights/index.html", intel=intel)


@insights_bp.route("/api/intelligence")
@login_required
def api_intelligence():
    """Return the full computed financial intelligence payload as JSON."""
    intel = intelligence_service.compute_intelligence(session["user_id"])
    return jsonify(intel)
