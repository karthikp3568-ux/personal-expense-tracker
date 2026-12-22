"""Personal finance assistant page and deterministic JSON Q&A endpoint."""

from flask import (
    Blueprint,
    current_app,
    jsonify,
    render_template,
    request,
    session,
)
from app.decorators import login_required
from app.services import assistant_service

assistant_bp = Blueprint("assistant", __name__, url_prefix="/assistant")


@assistant_bp.route("")
@login_required
def index():
    """Render the interactive finance assistant chat workspace."""
    return render_template(
        "assistant/index.html",
        quick_questions=assistant_service.QUICK_QUESTIONS,
    )


@assistant_bp.route("/api/ask", methods=["POST"])
@login_required
def api_ask():
    """Answer a natural-language question from the authenticated user's live data."""
    payload = request.get_json(silent=True) or {}
    question = payload.get("question")
    if question is None:
        question = request.form.get("question", "")
    question = str(question or "").strip()

    if not question:
        return (
            jsonify(
                {
                    "error": "Please enter a question.",
                    "answer": "Please enter a question so I can analyze your finances.",
                    "intent": "empty",
                    "data": {"supported_questions": assistant_service.QUICK_QUESTIONS},
                    "suggestions": assistant_service.QUICK_QUESTIONS[:4],
                }
            ),
            400,
        )

    currency_symbol = session.get("currency_symbol")
    if not currency_symbol:
        from app.models import settings_model

        prefs = settings_model.get_settings(session["user_id"])
        currency_symbol = (
            prefs.get("currency_symbol")
            or current_app.config.get("CURRENCY_SYMBOL", "₹")
        )
        session["currency_symbol"] = currency_symbol
    result = assistant_service.answer_question(
        user_id=session["user_id"],
        question=question,
        currency_symbol=currency_symbol,
    )
    return jsonify(result)
