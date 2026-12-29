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
from app.services import assistant_service, voice_entry_service

assistant_bp = Blueprint("assistant", __name__, url_prefix="/assistant")


@assistant_bp.route("")
@login_required
def index():
    """Render the interactive finance assistant chat workspace."""
    return render_template(
        "assistant/index.html",
        quick_questions=assistant_service.QUICK_QUESTIONS,
        entry_examples=voice_entry_service.EXAMPLES,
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


@assistant_bp.route("/api/undo", methods=["POST"])
@login_required
def api_undo():
    """Remove the entries the assistant just added for this user."""
    payload = request.get_json(silent=True)
    items = payload.get("created") if isinstance(payload, dict) else None
    valid = (
        isinstance(items, list)
        and 0 < len(items) <= 20
        and all(
            isinstance(i, dict)
            and i.get("type") in ("expense", "debt")
            and type(i.get("id")) is int
            for i in items
        )
    )
    if not valid:
        return jsonify({"answer": "There is nothing to undo.", "intent": "undo"}), 400
    try:
        removed = voice_entry_service.undo(session["user_id"], items)
    except ValueError as exc:
        return jsonify({"answer": str(exc), "intent": "undo"}), 409
    if not removed:
        return jsonify({"answer": "That entry was already removed.", "intent": "undo"}), 404
    return jsonify({"answer": "Undone. I removed that entry.", "intent": "undo"})
