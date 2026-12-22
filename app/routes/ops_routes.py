"""Observability, health probe, Prometheus metrics, and v2 overview API routes."""

from datetime import date
import threading
import time
from flask import Blueprint, Response, current_app, jsonify, request, session
from app import db as db_module
from app.decorators import login_required
from app.models import income_model, recurring_model, transaction_model
from app.services import intelligence_service

ops_bp = Blueprint("ops", __name__)

_START_TIME = time.monotonic()
_METRICS_LOCK = threading.Lock()
_REQUEST_COUNTS = {}
_TOTAL_REQUESTS = 0


def _escape_prom_label(value):
    """Escape Prometheus label values per text exposition format 0.0.4."""
    return str(value).replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n")


def register_metrics_hooks(app):
    """Attach idempotent in-process HTTP request counter hooks to the Flask app."""
    if app.extensions.get("ops_metrics_registered"):
        return
    app.extensions["ops_metrics_registered"] = True

    @app.after_request
    def _record_request_metrics(response):
        global _TOTAL_REQUESTS
        if request.endpoint == "ops.metrics":
            return response
        key = (
            request.method,
            request.endpoint or "unmatched",
            str(response.status_code),
        )
        with _METRICS_LOCK:
            _TOTAL_REQUESTS += 1
            _REQUEST_COUNTS[key] = _REQUEST_COUNTS.get(key, 0) + 1
        return response


def _extract_total(value):
    """Normalize dict or scalar aggregate query results into a float."""
    if isinstance(value, dict):
        return round(float(value.get("total") or 0), 2)
    return round(float(value or 0), 2)


@ops_bp.route("/health/live")
def health_live():
    """Lightweight liveness probe confirming the Flask process is responsive."""
    return jsonify({"status": "alive"}), 200


@ops_bp.route("/health/ready")
def health_ready():
    """Readiness probe verifying live database connectivity."""
    db_ok = db_module.check_db_connection(current_app)
    status_code = 200 if db_ok else 503
    return (
        jsonify(
            {
                "status": "ready" if db_ok else "unavailable",
                "database": "connected" if db_ok else "unreachable",
            }
        ),
        status_code,
    )


_DB_CACHE = {"ts": 0.0, "up": 0}
_DB_CACHE_TTL_SEC = 5.0


def _cached_db_up(app):
    now = time.monotonic()
    with _METRICS_LOCK:
        if now - _DB_CACHE["ts"] < _DB_CACHE_TTL_SEC:
            return _DB_CACHE["up"]
    db_up = 1 if db_module.check_db_connection(app) else 0
    with _METRICS_LOCK:
        _DB_CACHE["ts"] = now
        _DB_CACHE["up"] = db_up
    return db_up


@ops_bp.route("/metrics")
def metrics():
    """Expose application uptime, DB status, and HTTP counters in Prometheus format."""
    expected_token = current_app.config.get("METRICS_TOKEN")
    if expected_token:
        import hmac
        from flask import request as req

        auth_header = req.headers.get("Authorization", "")
        supplied = auth_header.removeprefix("Bearer ").strip()
        if not hmac.compare_digest(supplied, expected_token):
            return Response("Unauthorized\n", status=401, mimetype="text/plain")

    uptime_seconds = round(max(time.monotonic() - _START_TIME, 0.0), 3)
    db_up = _cached_db_up(current_app)
    app_version = _escape_prom_label(current_app.config.get("APP_VERSION", "3.0.0"))

    with _METRICS_LOCK:
        total_requests = _TOTAL_REQUESTS
        request_snapshot = sorted(_REQUEST_COUNTS.items())

    lines = [
        "# HELP expense_tracker_info Application metadata.",
        "# TYPE expense_tracker_info gauge",
        f'expense_tracker_info{{version="{app_version}"}} 1',
        "# HELP expense_tracker_uptime_seconds Process uptime in seconds.",
        "# TYPE expense_tracker_uptime_seconds gauge",
        f"expense_tracker_uptime_seconds {uptime_seconds}",
        "# HELP expense_tracker_db_up Database connectivity status (1=up, 0=down).",
        "# TYPE expense_tracker_db_up gauge",
        f"expense_tracker_db_up {db_up}",
        "# HELP expense_tracker_http_requests_total Total HTTP requests handled.",
        "# TYPE expense_tracker_http_requests_total counter",
        f"expense_tracker_http_requests_total {total_requests}",
    ]

    if request_snapshot:
        lines.extend(
            [
                "# HELP expense_tracker_http_requests_by_status_total HTTP requests by method, endpoint, and status.",
                "# TYPE expense_tracker_http_requests_by_status_total counter",
            ]
        )
        for (method, endpoint, status), count in request_snapshot:
            m_lbl = _escape_prom_label(method)
            e_lbl = _escape_prom_label(endpoint)
            s_lbl = _escape_prom_label(status)
            lines.append(
                f'expense_tracker_http_requests_by_status_total{{method="{m_lbl}",'
                f'endpoint="{e_lbl}",status="{s_lbl}"}} {count}'
            )

    payload = "\n".join(lines) + "\n"
    return Response(payload, mimetype="text/plain; version=0.0.4; charset=utf-8")


@ops_bp.route("/api/v2/overview")
@login_required
def api_v2_overview():
    """Return quick dashboard and command-palette financial summary stats."""
    user_id = session["user_id"]
    today = date.today()

    month_spend = _extract_total(
        transaction_model.get_period_total(user_id, today.year, today.month)
    )
    month_income = _extract_total(
        income_model.get_period_income_total(user_id, today.year, today.month)
    )
    net_savings = round(month_income - month_spend, 2)
    savings_rate = (
        round((net_savings / month_income) * 100.0, 1) if month_income > 0 else 0.0
    )

    due_bills = recurring_model.get_due_recurring(user_id, up_to_date=today)
    budget_statuses = intelligence_service.compute_budget_status(user_id, today)
    alert_statuses = {"warning", "exceeded", "over", "alert"}
    active_budget_alerts_count = sum(
        1
        for item in budget_statuses
        if item.get("status") in alert_statuses
        or item.get("is_alert")
        or item.get("is_warning")
        or item.get("is_exceeded")
    )

    intel = intelligence_service.compute_intelligence(user_id, today)
    health_score = intel.get("health_score", 0)
    if isinstance(health_score, dict):
        health_score = health_score.get("score", 0)

    return jsonify(
        {
            "month_label": today.strftime("%B %Y"),
            "month_spend": month_spend,
            "month_income": month_income,
            "net_savings": net_savings,
            "savings_rate": savings_rate,
            "due_bills_count": len(due_bills or []),
            "active_budget_alerts_count": active_budget_alerts_count,
            "health_score": health_score,
        }
    )
