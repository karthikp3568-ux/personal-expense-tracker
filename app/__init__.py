"""Flask application factory for the Personal Expense Tracker."""

import logging
from flask import Flask, jsonify, render_template, session
from flask_mail import Mail
from flask_wtf.csrf import CSRFError, CSRFProtect
from config import get_config
from app.constants import CATEGORY_COLORS, CATEGORY_ICONS, INCOME_ICONS
from app import db as db_module
from app.models import user_model

csrf = CSRFProtect()
mail = Mail()
logger = logging.getLogger(__name__)


def _format_currency(value, symbol="₹"):
    try:
        amount = float(value or 0)
    except (TypeError, ValueError):
        amount = 0.0
    return f"{symbol}{amount:,.2f}"


def create_app(config_name=None, config_override=None):
    """Create and configure the Flask application instance."""
    app = Flask(__name__)
    config_cls = get_config(config_name)
    app.config.from_object(config_cls)
    if config_override:
        app.config.update(config_override)

    # Initialize extensions
    csrf.init_app(app)
    mail.init_app(app)
    db_module.init_db_hooks(app)

    # Register Jinja helpers & filters
    app.jinja_env.filters["currency"] = lambda val: _format_currency(
        val, app.config.get("CURRENCY_SYMBOL", "₹")
    )

    @app.context_processor
    def inject_globals():
        current_user = None
        user_id = session.get("user_id")
        if user_id:
            try:
                current_user = user_model.get_user_by_id(user_id)
            except Exception:
                current_user = None
        return {
            "app_name": app.config.get("APP_NAME", "Personal Expense Tracker"),
            "currency_symbol": app.config.get("CURRENCY_SYMBOL", "₹"),
            "current_user": current_user,
            "category_icons": CATEGORY_ICONS,
            "category_colors": CATEGORY_COLORS,
            "income_icons": INCOME_ICONS,
        }

    # Security response headers
    @app.after_request
    def add_security_headers(response):
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "SAMEORIGIN")
        response.headers.setdefault(
            "Referrer-Policy", "strict-origin-when-cross-origin"
        )
        return response

    # Register blueprints
    from app.routes.analytics_routes import analytics_bp
    from app.routes.auth_routes import auth_bp
    from app.routes.budget_routes import budget_bp
    from app.routes.dashboard_routes import dashboard_bp
    from app.routes.expense_routes import expense_bp
    from app.routes.goal_routes import goal_bp
    from app.routes.income_routes import income_bp
    from app.routes.insights_routes import insights_bp
    from app.routes.main_routes import main_bp
    from app.routes.ops_routes import ops_bp, register_metrics_hooks
    from app.routes.recurring_routes import recurring_bp
    from app.routes.transfer_routes import transfer_bp

    app.register_blueprint(main_bp)
    app.register_blueprint(auth_bp)
    app.register_blueprint(dashboard_bp)
    app.register_blueprint(expense_bp)
    app.register_blueprint(transfer_bp)
    app.register_blueprint(analytics_bp)
    app.register_blueprint(budget_bp)
    app.register_blueprint(income_bp)
    app.register_blueprint(recurring_bp)
    app.register_blueprint(goal_bp)
    app.register_blueprint(insights_bp)
    app.register_blueprint(ops_bp)

    register_metrics_hooks(app)

    # Health check endpoint for Docker & CI readiness probes
    @app.route("/health")
    def health():
        db_ok = db_module.check_db_connection(app)
        status_code = 200 if db_ok else 503
        return (
            jsonify(
                {
                    "status": "healthy" if db_ok else "degraded",
                    "database": "connected" if db_ok else "unreachable",
                }
            ),
            status_code,
        )

    # Error handlers (never expose internal stack traces)
    @app.errorhandler(CSRFError)
    def handle_csrf_error(error):
        return (
            render_template(
                "errors/403.html",
                message="Your session or security token expired. Please refresh and try again.",
            ),
            400,
        )

    @app.errorhandler(403)
    def forbidden(error):
        return render_template("errors/403.html"), 403

    @app.errorhandler(404)
    def not_found(error):
        return render_template("errors/404.html"), 404

    @app.errorhandler(500)
    def internal_error(error):
        logger.exception("Unhandled server error: %s", error)
        return render_template("errors/500.html"), 500

    return app
