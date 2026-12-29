"""Advanced settings routes: profile, preferences, JSON archive export, account deletion."""

import json
from datetime import date, datetime, timezone
from decimal import Decimal
from flask import (
    Blueprint,
    Response,
    flash,
    redirect,
    render_template,
    session,
    url_for,
)
from werkzeug.security import check_password_hash
from app.decorators import login_required
from app.forms.v3_forms import (
    DeleteAccountForm,
    SettingsPrefsForm,
    SettingsProfileForm,
)
from app.models import (
    audit_model,
    budget_model,
    debt_model,
    goal_model,
    income_model,
    recurring_model,
    settings_model,
    subscription_model,
    transaction_model,
    user_model,
)

settings_bp = Blueprint("settings", __name__, url_prefix="/settings")


def _json_default(obj):
    if isinstance(obj, Decimal):
        return float(obj.quantize(Decimal("0.01")))
    if isinstance(obj, (datetime, date)):
        return obj.isoformat()
    return str(obj)


def _build_forms(user, settings, profile_form=None, prefs_form=None, delete_form=None):
    if profile_form is None:
        profile_form = SettingsProfileForm(
            first_name=user.get("first_name", "") if user else "",
            last_name=user.get("last_name", "") if user else "",
            email=user.get("email", "") if user else "",
        )
    if prefs_form is None:
        prefs_form = SettingsPrefsForm(
            currency_symbol=settings.get("currency_symbol", "₹"),
            theme=settings.get("theme", "light"),
            notify_budget=bool(settings.get("notify_budget", 1)),
            notify_recurring=bool(settings.get("notify_recurring", 1)),
            notify_subscriptions=bool(settings.get("notify_subscriptions", 1)),
            notify_goals=bool(settings.get("notify_goals", 1)),
            notify_summary=bool(settings.get("notify_summary", 1)),
        )
    if delete_form is None:
        delete_form = DeleteAccountForm()
    return profile_form, prefs_form, delete_form


@settings_bp.route("", methods=["GET"])
@login_required
def index():
    """Render advanced account settings, preferences, export, and danger zone."""
    user_id = session["user_id"]
    user = user_model.get_user_by_id(user_id)
    settings = settings_model.get_settings(user_id)
    profile_form, prefs_form, delete_form = _build_forms(user, settings)
    return render_template(
        "settings/index.html",
        user=user,
        settings=settings,
        profile_form=profile_form,
        prefs_form=prefs_form,
        delete_form=delete_form,
    )


@settings_bp.route("/profile", methods=["POST"])
@login_required
def update_profile():
    """Update the authenticated user's name and email address."""
    user_id = session["user_id"]
    user = user_model.get_user_by_id(user_id)
    settings = settings_model.get_settings(user_id)
    profile_form = SettingsProfileForm()

    if profile_form.validate_on_submit():
        first_name = (profile_form.first_name.data or "").strip()
        last_name = (profile_form.last_name.data or "").strip()
        email = (profile_form.email.data or "").strip().lower()
        try:
            settings_model.update_user_profile(user_id, first_name, last_name, email)
            audit_model.log_event(
                user_id,
                "profile.updated",
                f"Updated profile details ({first_name} {last_name}, {email})",
            )
            flash("Profile updated successfully.", "success")
            return redirect(url_for("settings.index"))
        except ValueError as exc:
            profile_form.email.errors.append(str(exc))
            flash(str(exc), "danger")
    else:
        flash("Please correct the errors in the profile form.", "danger")

    _, prefs_form, delete_form = _build_forms(
        user, settings, profile_form=profile_form
    )
    return (
        render_template(
            "settings/index.html",
            user=user,
            settings=settings,
            profile_form=profile_form,
            prefs_form=prefs_form,
            delete_form=delete_form,
        ),
        400,
    )


@settings_bp.route("/preferences", methods=["POST"])
@login_required
def update_preferences():
    """Save currency, theme, and smart notification preferences."""
    user_id = session["user_id"]
    user = user_model.get_user_by_id(user_id)
    settings = settings_model.get_settings(user_id)
    prefs_form = SettingsPrefsForm()

    if prefs_form.validate_on_submit():
        currency = prefs_form.currency_symbol.data
        theme = prefs_form.theme.data
        settings_model.upsert_settings(
            user_id=user_id,
            currency_symbol=currency,
            theme=theme,
            notify_budget=prefs_form.notify_budget.data,
            notify_recurring=prefs_form.notify_recurring.data,
            notify_subscriptions=prefs_form.notify_subscriptions.data,
            notify_goals=prefs_form.notify_goals.data,
            notify_summary=prefs_form.notify_summary.data,
        )
        session["currency_symbol"] = currency
        session["theme"] = theme
        audit_model.log_event(
            user_id,
            "settings.updated",
            f"Updated preferences (currency={currency}, theme={theme})",
        )
        flash("Preferences saved successfully.", "success")
        return redirect(url_for("settings.index"))

    flash("Please correct the errors in your preferences.", "danger")
    profile_form, _, delete_form = _build_forms(user, settings, prefs_form=prefs_form)
    return (
        render_template(
            "settings/index.html",
            user=user,
            settings=settings,
            profile_form=profile_form,
            prefs_form=prefs_form,
            delete_form=delete_form,
        ),
        400,
    )


@settings_bp.route("/export-data", methods=["GET"])
@login_required
def export_data():
    """Download a complete personal JSON archive of the user's financial data."""
    user_id = session["user_id"]
    user = user_model.get_user_by_id(user_id)
    settings = settings_model.get_settings(user_id)
    expenses = transaction_model.list_transactions(user_id, limit=100000, offset=0)
    incomes = income_model.list_income(user_id, limit=100000, offset=0)
    budgets = budget_model.list_budgets(user_id)
    goals = goal_model.list_goals(user_id)
    recurring = recurring_model.list_recurring(user_id)
    subscriptions = subscription_model.list_subscriptions(user_id)

    archive = {
        "exported_at": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
        "user": user,
        "settings": settings,
        "expenses": expenses,
        "income": incomes,
        "budgets": budgets,
        "goals": goals,
        "recurring": recurring,
        "subscriptions": subscriptions,
        "lend_borrow": debt_model.list_entries(user_id),
    }
    payload = json.dumps(archive, indent=2, default=_json_default)
    username = (user.get("username") if user else "account") or "account"
    safe_username = "".join(ch for ch in username if ch.isalnum() or ch in "_-") or "account"
    filename = f"expense_tracker_archive_{safe_username}.json"

    audit_model.log_event(
        user_id,
        "settings.exported_data",
        f"Exported personal JSON archive ({len(expenses)} expenses, {len(incomes)} income)",
    )
    return Response(
        payload,
        mimetype="application/json",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@settings_bp.route("/delete-account", methods=["POST"])
@login_required
def delete_account():
    """Permanently delete the authenticated user's account after verification."""
    user_id = session["user_id"]
    user = user_model.get_user_with_password_by_id(user_id)
    settings = settings_model.get_settings(user_id)
    delete_form = DeleteAccountForm()

    if delete_form.validate_on_submit():
        if user and check_password_hash(user["password_hash"], delete_form.password.data):
            settings_model.delete_user_account(user_id)
            session.clear()
            flash("Your account and all associated data have been permanently deleted.", "info")
            return redirect(url_for("main.landing"))
        delete_form.password.errors.append("Incorrect password. Account was not deleted.")
        flash("Password verification failed. Account was not deleted.", "danger")
    else:
        flash("Please type DELETE and enter your password to confirm deletion.", "danger")

    profile_form, prefs_form, _ = _build_forms(
        user, settings, delete_form=delete_form
    )
    return (
        render_template(
            "settings/index.html",
            user=user,
            settings=settings,
            profile_form=profile_form,
            prefs_form=prefs_form,
            delete_form=delete_form,
        ),
        400,
    )
