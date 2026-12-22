"""Authentication routes: register, login, logout, forgot & reset password."""

from urllib.parse import urlparse
from flask import (
    Blueprint,
    current_app,
    flash,
    redirect,
    render_template,
    request,
    session,
    url_for,
)
from app import mail
from app.decorators import guest_only
from app.forms.auth_forms import (
    ForgotPasswordForm,
    LoginForm,
    RegisterForm,
    ResetPasswordForm,
)
from app.services import auth_service

auth_bp = Blueprint("auth", __name__)


def _is_safe_redirect_target(target):
    """Ensure next redirect URL stays strictly on the same origin."""
    if not target:
        return False
    parsed = urlparse(target)
    return not parsed.scheme and not parsed.netloc and target.startswith("/") and not target.startswith("//")


@auth_bp.route("/register", methods=["GET", "POST"])
@guest_only
def register():
    """Handle new user registration with duplicate and format validation."""
    form = RegisterForm()
    if form.validate_on_submit():
        user_id, error = auth_service.register_user(
            first_name=form.first_name.data,
            last_name=form.last_name.data,
            email=form.email.data,
            username=form.username.data,
            password=form.password.data,
        )
        if error:
            flash(error, "danger")
            return render_template("auth/register.html", form=form), 400

        flash("Account created successfully! Please sign in.", "success")
        return redirect(url_for("auth.login"))

    status = 400 if request.method == "POST" else 200
    return render_template("auth/register.html", form=form), status


@auth_bp.route("/login", methods=["GET", "POST"])
@guest_only
def login():
    """Authenticate user credentials and establish a hardened session."""
    form = LoginForm()
    if form.validate_on_submit():
        user = auth_service.authenticate_user(
            identifier=form.identifier.data,
            password=form.password.data,
        )
        if not user:
            flash("Invalid username/email or password.", "danger")
            return render_template("auth/login.html", form=form), 401

        # Rotate session to prevent session fixation attacks
        session.clear()
        session.permanent = True
        session["user_id"] = user["id"]
        session["username"] = user["username"]
        flash(f"Welcome back, {user['first_name']}!", "success")

        next_page = request.args.get("next")
        if _is_safe_redirect_target(next_page):
            return redirect(next_page)
        return redirect(url_for("dashboard.index"))

    status = 400 if request.method == "POST" else 200
    return render_template("auth/login.html", form=form), status


@auth_bp.route("/logout", methods=["POST"])
def logout():
    """Clear the authenticated session via CSRF-protected POST."""
    session.clear()
    flash("You have been signed out safely.", "info")
    return redirect(url_for("main.landing"))


@auth_bp.route("/forgot-password", methods=["GET", "POST"])
@guest_only
def forgot_password():
    """Request a time-limited password reset email."""
    form = ForgotPasswordForm()
    dev_reset_url = None
    if form.validate_on_submit():
        sent_ok, reset_url = auth_service.send_password_reset_email(
            mail=mail,
            email=form.email.data,
        )
        if not sent_ok:
            flash(
                "We could not send the reset email right now. Please check mail settings or try again later.",
                "danger",
            )
            return render_template("auth/forgot_password.html", form=form), 500

        flash(
            "If an account matches that email address, a password reset link has been sent.",
            "info",
        )
        # Only display direct link in local development when MAIL_SUPPRESS_SEND is enabled
        if (
            reset_url
            and current_app.config.get("DEBUG")
            and current_app.config.get("MAIL_SUPPRESS_SEND")
        ):
            dev_reset_url = reset_url
            return render_template(
                "auth/forgot_password.html", form=form, dev_reset_url=dev_reset_url
            )

        return redirect(url_for("auth.login"))

    status = 400 if request.method == "POST" else 200
    return (
        render_template(
            "auth/forgot_password.html", form=form, dev_reset_url=dev_reset_url
        ),
        status,
    )


@auth_bp.route("/reset-password/<token>", methods=["GET", "POST"])
@guest_only
def reset_password(token):
    """Verify time-limited reset token and update password."""
    user = auth_service.verify_reset_token(token)
    if not user:
        flash("That password reset link is invalid or has expired.", "danger")
        return redirect(url_for("auth.forgot_password"))

    form = ResetPasswordForm()
    if form.validate_on_submit():
        ok, message = auth_service.reset_password_with_token(token, form.password.data)
        flash(message, "success" if ok else "danger")
        if ok:
            return redirect(url_for("auth.login"))
        return redirect(url_for("auth.forgot_password"))

    status = 400 if request.method == "POST" else 200
    return (
        render_template("auth/reset_password.html", form=form, token=token),
        status,
    )
