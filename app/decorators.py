"""Route protection decorators for authentication state."""

from functools import wraps
from flask import flash, redirect, request, session, url_for


def login_required(view):
    """Redirect unauthenticated visitors to the login page."""

    @wraps(view)
    def wrapped_view(*args, **kwargs):
        if not session.get("user_id"):
            flash("Please log in to access that page.", "warning")
            return redirect(url_for("auth.login", next=request.full_path))
        return view(*args, **kwargs)

    return wrapped_view


def guest_only(view):
    """Redirect authenticated users away from login/register pages to dashboard."""

    @wraps(view)
    def wrapped_view(*args, **kwargs):
        if session.get("user_id"):
            return redirect(url_for("dashboard.index"))
        return view(*args, **kwargs)

    return wrapped_view
