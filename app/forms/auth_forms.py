"""Authentication and profile forms with strict server-side validation."""

import re
from flask_wtf import FlaskForm
from wtforms import PasswordField, StringField, SubmitField
from wtforms.validators import DataRequired, Email, EqualTo, Length, ValidationError


def _validate_strong_password(form, field):
    """Require at least one letter and one digit for account passwords."""
    value = field.data or ""
    if not re.search(r"[A-Za-z]", value) or not re.search(r"\d", value):
        raise ValidationError(
            "Password must contain at least one letter and one number."
        )


def _validate_username_chars(form, field):
    """Restrict usernames to letters, digits, underscores, and dots."""
    value = field.data or ""
    if not re.fullmatch(r"[A-Za-z0-9_.]+", value):
        raise ValidationError(
            "Username may contain only letters, numbers, underscores, and dots."
        )


class RegisterForm(FlaskForm):
    """New user registration form."""

    first_name = StringField(
        "First Name",
        validators=[
            DataRequired(message="First name is required."),
            Length(min=2, max=50, message="First name must be 2–50 characters."),
        ],
    )
    last_name = StringField(
        "Last Name",
        validators=[
            DataRequired(message="Last name is required."),
            Length(min=1, max=50, message="Last name must be 1–50 characters."),
        ],
    )
    email = StringField(
        "Email Address",
        validators=[
            DataRequired(message="Email address is required."),
            Email(message="Please enter a valid email address."),
            Length(max=120),
        ],
    )
    username = StringField(
        "Username",
        validators=[
            DataRequired(message="Username is required."),
            Length(min=3, max=50, message="Username must be 3–50 characters."),
            _validate_username_chars,
        ],
    )
    password = PasswordField(
        "Password",
        validators=[
            DataRequired(message="Password is required."),
            Length(min=8, max=128, message="Password must be at least 8 characters."),
            _validate_strong_password,
        ],
    )
    confirm_password = PasswordField(
        "Confirm Password",
        validators=[
            DataRequired(message="Please confirm your password."),
            EqualTo("password", message="Passwords must match."),
        ],
    )
    submit = SubmitField("Create Account")


class LoginForm(FlaskForm):
    """User login form accepting either username or email."""

    identifier = StringField(
        "Username or Email",
        validators=[
            DataRequired(message="Enter your username or email address."),
            Length(max=120),
        ],
    )
    password = PasswordField(
        "Password",
        validators=[DataRequired(message="Password is required.")],
    )
    submit = SubmitField("Sign In")


class ForgotPasswordForm(FlaskForm):
    """Request a time-limited password reset email."""

    email = StringField(
        "Registered Email Address",
        validators=[
            DataRequired(message="Email address is required."),
            Email(message="Please enter a valid email address."),
            Length(max=120),
        ],
    )
    submit = SubmitField("Send Reset Link")


class ResetPasswordForm(FlaskForm):
    """Set a new password using a verified reset token."""

    password = PasswordField(
        "New Password",
        validators=[
            DataRequired(message="New password is required."),
            Length(min=8, max=128, message="Password must be at least 8 characters."),
            _validate_strong_password,
        ],
    )
    confirm_password = PasswordField(
        "Confirm New Password",
        validators=[
            DataRequired(message="Please confirm your new password."),
            EqualTo("password", message="Passwords must match."),
        ],
    )
    submit = SubmitField("Reset Password")


class ChangePasswordForm(FlaskForm):
    """Authenticated password update form on the profile page."""

    current_password = PasswordField(
        "Current Password",
        validators=[DataRequired(message="Current password is required.")],
    )
    new_password = PasswordField(
        "New Password",
        validators=[
            DataRequired(message="New password is required."),
            Length(min=8, max=128, message="Password must be at least 8 characters."),
            _validate_strong_password,
        ],
    )
    confirm_password = PasswordField(
        "Confirm New Password",
        validators=[
            DataRequired(message="Please confirm your new password."),
            EqualTo("new_password", message="Passwords must match."),
        ],
    )
    submit = SubmitField("Update Password")
