"""Authentication, password hashing, and time-limited reset token services."""

import logging
from flask import current_app, render_template, url_for
from flask_mail import Message
from itsdangerous import BadSignature, SignatureExpired, URLSafeTimedSerializer
from pymysql.err import IntegrityError
from werkzeug.security import check_password_hash, generate_password_hash
from app.models import user_model

logger = logging.getLogger(__name__)

RESET_TOKEN_SALT = "password-reset-salt"


def _get_serializer():
    return URLSafeTimedSerializer(current_app.config["SECRET_KEY"])


def register_user(first_name, last_name, email, username, password):
    """Register a new user after checking duplicate email and username.

    Returns a tuple (user_id, error_message).
    """
    clean_first = first_name.strip()
    clean_last = last_name.strip()
    clean_email = email.strip().lower()
    clean_username = username.strip()

    if user_model.get_user_by_email(clean_email):
        return None, "An account with this email address already exists."

    if user_model.get_user_by_username(clean_username):
        return None, "This username is already taken. Please choose another."

    password_hash = generate_password_hash(password)
    try:
        user_id = user_model.create_user(
            clean_first, clean_last, clean_email, clean_username, password_hash
        )
        return user_id, None
    except IntegrityError:
        return None, "An account with this email or username already exists."


def authenticate_user(identifier, password):
    """Verify credentials using username or email. Returns user dict or None."""
    user = user_model.get_user_by_identifier(identifier.strip())
    if not user:
        return None
    if not check_password_hash(user["password_hash"], password):
        return None
    return user


def change_user_password(user_id, current_password, new_password):
    """Change an authenticated user's password after verifying the current one.

    Returns (success: bool, message: str).
    """
    user = user_model.get_user_with_password_by_id(user_id)
    if not user:
        return False, "Account not found."

    if not check_password_hash(user["password_hash"], current_password):
        return False, "Your current password is incorrect."

    if check_password_hash(user["password_hash"], new_password):
        return False, "New password must be different from your current password."

    new_hash = generate_password_hash(new_password)
    user_model.update_password_hash(user_id, new_hash)
    return True, "Your password has been updated successfully."


def generate_reset_token(user_id, email):
    """Generate a signed, time-limited password reset token."""
    serializer = _get_serializer()
    return serializer.dumps({"uid": user_id, "email": email}, salt=RESET_TOKEN_SALT)


def verify_reset_token(token):
    """Validate a password reset token and return payload dict or None."""
    serializer = _get_serializer()
    max_age = current_app.config.get("PASSWORD_RESET_MAX_AGE", 1800)
    try:
        payload = serializer.loads(token, salt=RESET_TOKEN_SALT, max_age=max_age)
    except (SignatureExpired, BadSignature):
        return None

    user = user_model.get_user_by_id(payload.get("uid"))
    if not user or user["email"].lower() != str(payload.get("email", "")).lower():
        return None
    return user


def reset_password_with_token(token, new_password):
    """Verify reset token and update the corresponding user's password."""
    user = verify_reset_token(token)
    if not user:
        return False, "The password reset link is invalid or has expired."

    new_hash = generate_password_hash(new_password)
    user_model.update_password_hash(user["id"], new_hash)
    return True, "Your password has been reset. You can now sign in."


def send_password_reset_email(mail, email):
    """Generate and send a reset email if the address belongs to a user.

    Always returns True externally so callers can avoid user-enumeration leaks.
    Returns (sent_ok: bool, reset_url_for_dev: Optional[str]).
    """
    user = user_model.get_user_by_email(email.strip().lower())
    if not user:
        return True, None

    token = generate_reset_token(user["id"], user["email"])
    reset_url = url_for("auth.reset_password", token=token, _external=True)

    msg = Message(
        subject="Password Reset Request — Personal Expense Tracker",
        recipients=[user["email"]],
    )
    msg.body = render_template(
        "emails/reset_password.txt",
        user=user,
        reset_url=reset_url,
        expiry_minutes=current_app.config.get("PASSWORD_RESET_MAX_AGE", 1800) // 60,
    )
    msg.html = render_template(
        "emails/reset_password.html",
        user=user,
        reset_url=reset_url,
        expiry_minutes=current_app.config.get("PASSWORD_RESET_MAX_AGE", 1800) // 60,
    )

    if current_app.config.get("MAIL_SUPPRESS_SEND", False):
        logger.info(
            "MAIL_SUPPRESS_SEND is active. Password reset URL for %s: %s",
            user["email"],
            reset_url,
        )
        return True, reset_url

    try:
        mail.send(msg)
        return True, None
    except Exception as exc:
        logger.error("Failed to send password reset email: %s", exc)
        return False, None
