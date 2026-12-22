"""Regression tests verifying every fix identified by the 3-agent peer review."""

import re
from datetime import date, timedelta
from decimal import Decimal
import pathlib
import pytest


def test_backslash_open_redirect_blocked(app):
    from app.decorators import is_safe_redirect_target

    with app.test_request_context("/login", base_url="http://localhost:5000"):
        assert is_safe_redirect_target("/dashboard") is True
        assert is_safe_redirect_target("/expenses/history?page=2") is True
        assert is_safe_redirect_target("//evil.example") is False
        assert is_safe_redirect_target("/\\evil.example") is False
        assert is_safe_redirect_target("https://evil.example") is False
        assert is_safe_redirect_target("/ok\r\nSet-Cookie:x=1") is False


def test_metrics_version_3_and_optional_bearer_token(app, client):
    r = client.get("/metrics")
    assert r.status_code == 200
    assert b'expense_tracker_info{version="3.0.0"} 1' in r.data

    app.config["METRICS_TOKEN"] = "super-secret-scrape-token"
    try:
        assert client.get("/metrics").status_code == 401
        assert (
            client.get("/metrics", headers={"Authorization": "Bearer wrong"}).status_code
            == 401
        )
        ok = client.get(
            "/metrics",
            headers={"Authorization": "Bearer super-secret-scrape-token"},
        )
        assert ok.status_code == 200
    finally:
        app.config["METRICS_TOKEN"] = None


def test_command_palette_urls_exist_in_flask_url_map(app):
    js_path = pathlib.Path(__file__).resolve().parent.parent / "app" / "static" / "js" / "futuristic.js"
    js_text = js_path.read_text(encoding="utf-8")
    urls = re.findall(r'url:\s*"(/[^"]+)"', js_text)
    assert len(urls) >= 18
    registered_rules = {r.rule for r in app.url_map.iter_rules()}
    missing = [u for u in urls if u not in registered_rules]
    assert missing == [], f"Command Palette links missing in Flask url_map: {missing}"


def test_assistant_year_spend_query_returns_year_total(
    client, register_and_login, add_expense_record
):
    register_and_login()
    today = date.today()
    prev_month_date = (today.replace(day=1) - timedelta(days=5))
    add_expense_record("500.00", "Food", "Current month meal", today)
    if prev_month_date.year == today.year:
        add_expense_record("1200.00", "Rent", "Earlier this year rent", prev_month_date)
        expected = "1,700.00"
    else:
        expected = "500.00"

    r = client.post("/assistant/api/ask", json={"question": "How much did I spend this year?"})
    assert r.status_code == 200
    payload = r.get_json()
    assert payload["intent"] == "year_spend"
    assert expected in payload["answer"]


def test_overdue_subscription_emits_danger_notification(client, register_and_login):
    register_and_login()
    past_due = (date.today() - timedelta(days=3)).isoformat()
    client.post(
        "/subscriptions",
        data={
            "name": "Forgotten SaaS",
            "category": "Bills and Taxes",
            "price": "499.00",
            "billing_cycle": "monthly",
            "renewal_date": past_due,
        },
    )
    page = client.get("/notifications")
    assert page.status_code == 200
    assert b"Overdue Subscription" in page.data
    assert b"Forgotten SaaS" in page.data


def test_notification_preference_suppression(app, client, register_and_login, add_expense_record):
    register_and_login()
    add_expense_record("1500.00", "Food", "Over budget dinner", date.today())
    client.post(
        "/budgets",
        data={"category": "Food", "monthly_limit": "1000.00", "alert_threshold": "75"},
    )
    # Disable budget & summary notifications
    client.post(
        "/settings/preferences",
        data={
            "currency_symbol": "₹",
            "theme": "light",
            "notify_recurring": "y",
            "notify_subscriptions": "y",
            "notify_goals": "y",
        },
    )
    page = client.get("/notifications")
    assert page.status_code == 200
    assert b"Budget Exceeded" not in page.data
    assert b"Monthly Summary" not in page.data


def test_shared_service_equal_rounding_and_custom_validation():
    from app.services import shared_service

    splits = shared_service.compute_equal_splits(Decimal("100.00"), [1, 2, 3])
    assert sum(amount for _, amount in splits) == Decimal("100.00")
    assert [a for _, a in splits] == [Decimal("33.34"), Decimal("33.33"), Decimal("33.33")]

    with pytest.raises(ValueError):
        shared_service.validate_custom_splits(Decimal("100.00"), {1: "40.00", 2: "50.00"})
    with pytest.raises(ValueError):
        shared_service.validate_custom_splits(Decimal("100.00"), {1: "-10.00", 2: "110.00"})


def test_shared_member_flash_does_not_leak_account_existence(client, register_and_login):
    register_and_login(first_name="Victim", email="victim@example.com", username="victim")
    client.post("/logout")
    register_and_login(first_name="Alice", email="alice@example.com", username="alice")
    client.post("/shared", data={"name": "Probe Group", "description": ""})
    from app.models import shared_model, user_model

    with client.application.app_context():
        aid = user_model.get_user_by_username("alice")["id"]
        gid = shared_model.list_user_groups(aid)[0]["id"]

    r1 = client.post(
        f"/shared/{gid}/members",
        data={"display_name": "Victim", "email": "victim@example.com"},
        follow_redirects=True,
    )
    assert b"linked their registered account" not in r1.data
    assert b"Added Victim to the group." in r1.data


def test_csrf_protection_enforced_when_enabled(app):
    app.config["WTF_CSRF_ENABLED"] = True
    try:
        c = app.test_client()
        resp = c.post(
            "/login",
            data={"identifier": "nobody", "password": "wrong"},
        )
        assert resp.status_code == 400
    finally:
        app.config["WTF_CSRF_ENABLED"] = False


def test_devops_showcase_page_public_and_authenticated(client, register_and_login):
    pub = client.get("/devops")
    assert pub.status_code == 200
    for marker in (b"Why This Project Is DevOps", b"Dockerfile", b"GitHub Actions", b"Prometheus", b"/metrics"):
        assert marker in pub.data

    register_and_login()
    auth_resp = client.get("/devops")
    assert auth_resp.status_code == 200
    assert b"All DevOps Practices Used in This Website" in auth_resp.data
    assert b"Live Repository DevOps Artifacts" in auth_resp.data
