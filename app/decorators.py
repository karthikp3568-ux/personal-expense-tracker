"""Route protection decorators for authentication state."""

from functools import wraps
from urllib.parse import urljoin, urlparse
from flask import flash, redirect, request, session, url_for


def is_safe_redirect_target(target):
    """Validate that a redirect target stays strictly on the same origin."""
    if not target or not isinstance(target, str):
        return False
    cleaned = target.strip()
    if "\\" in cleaned or any(ord(ch) < 32 or ord(ch) == 127 for ch in cleaned):
        return False
    parsed = urlparse(cleaned)
    if (
        parsed.scheme
        or parsed.netloc
        or not cleaned.startswith("/")
        or cleaned.startswith("//")
    ):
        return False
    host_url = urlparse(request.host_url)
    test_url = urlparse(urljoin(request.host_url, cleaned))
    return test_url.scheme in ("http", "https") and test_url.netloc == host_url.netloc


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
