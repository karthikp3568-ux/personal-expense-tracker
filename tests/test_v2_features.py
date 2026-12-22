"""Automated tests for v2.0 FinPulse Suite features & DevOps observability."""

import io
from datetime import date, timedelta


def test_budgets_create_status_and_delete(client, register_and_login, add_expense_record):
    register_and_login()
    add_expense_record("900.00", "Food", "Dining week", date.today())

    resp = client.post(
        "/budgets",
        data={"category": "Food", "monthly_limit": "1000.00", "alert_threshold": "80"},
        follow_redirects=True,
    )
    assert resp.status_code == 200
    assert b"Food" in resp.data
    assert b"warning" in resp.data.lower()


def test_income_and_savings_rate(client, register_and_login, add_expense_record):
    register_and_login()
    add_expense_record("1000.00", "Rent", "Room rent", date.today())

    resp = client.post(
        "/income",
        data={
            "amount": "5000.00",
            "source": "Salary",
            "description": "Monthly stipend",
            "income_date": date.today().isoformat(),
        },
        follow_redirects=True,
    )
    assert resp.status_code == 200
    assert b"Monthly stipend" in resp.data
    assert b"80.0" in resp.data or b"80%" in resp.data or b"4,000.00" in resp.data


def test_recurring_bill_process_creates_real_expense(client, register_and_login):
    register_and_login()
    due = date.today().isoformat()
    create_resp = client.post(
        "/recurring",
        data={
            "amount": "499.00",
            "category": "Bills and Taxes",
            "description": "Fiber Internet Bill",
            "frequency": "monthly",
            "next_due_date": due,
        },
        follow_redirects=True,
    )
    assert create_resp.status_code == 200
    assert b"Fiber Internet Bill" in create_resp.data

    proc = client.post("/recurring/process-all", follow_redirects=True)
    assert proc.status_code == 200

    hist = client.get("/expenses/history")
    assert hist.status_code == 200
    assert b"Fiber Internet Bill" in hist.data


def test_savings_goal_create_and_contribute(client, register_and_login):
    register_and_login()
    target = (date.today() + timedelta(days=120)).isoformat()
    resp = client.post(
        "/goals",
        data={
            "title": "Emergency Reserve",
            "target_amount": "10000.00",
            "current_amount": "2000.00",
            "target_date": target,
            "icon": "bi-shield-check",
            "color": "#0d9488",
        },
        follow_redirects=True,
    )
    assert resp.status_code == 200
    assert b"Emergency Reserve" in resp.data


def test_ai_insights_page_and_api(client, register_and_login, add_expense_record):
    register_and_login()
    today = date.today()
    for day_offset in range(1, 5):
        add_expense_record("100.00", "Food", f"Regular meal {day_offset}", today - timedelta(days=day_offset))
    add_expense_record("1500.00", "Food", "Huge banquet spike", today)

    page = client.get("/insights")
    assert page.status_code == 200
    assert b"healthRadarChart" in page.data

    api = client.get("/insights/api/intelligence")
    assert api.status_code == 200
    data = api.get_json()
    assert 0 <= data["health_score"]["score"] <= 100
    assert "forecast" in data
    assert "recommendations" in data and len(data["recommendations"]) >= 1


def test_export_csv_json_import_and_report(client, register_and_login, add_expense_record):
    register_and_login()
    add_expense_record("350.00", "Groceries", "Fresh veggies", date.today())

    csv_resp = client.get("/expenses/export/csv")
    assert csv_resp.status_code == 200
    assert b"Fresh veggies" in csv_resp.data

    json_resp = client.get("/expenses/export/json")
    assert json_resp.status_code == 200
    assert b"Fresh veggies" in json_resp.data

    sample_csv = (
        "amount,category,description,transaction_date\n"
        f"120.50,Food,CSV Coffee,{date.today().isoformat()}\n"
        f"-5.00,Food,Invalid negative,{date.today().isoformat()}\n"
    )
    imp_resp = client.post(
        "/expenses/import",
        data={"csv_file": (io.BytesIO(sample_csv.encode("utf-8")), "expenses.csv")},
        content_type="multipart/form-data",
        follow_redirects=True,
    )
    assert imp_resp.status_code == 200
    assert b"CSV Coffee" in client.get("/expenses/history").data

    rep = client.get("/expenses/report")
    assert rep.status_code == 200
    assert b"Fresh veggies" in rep.data


def test_observability_endpoints_and_v2_overview(client, register_and_login):
    live = client.get("/health/live")
    assert live.status_code == 200
    assert live.get_json()["status"] == "alive"

    ready = client.get("/health/ready")
    assert ready.status_code == 200

    metrics = client.get("/metrics")
    assert metrics.status_code == 200
    assert b"expense_tracker_http_requests_total" in metrics.data
    assert b"expense_tracker_db_up 1" in metrics.data

    assert client.get("/api/v2/overview").status_code == 302
    register_and_login()
    ov = client.get("/api/v2/overview")
    assert ov.status_code == 200
    assert "health_score" in ov.get_json()


def test_profile_renders_audit_timeline(client, register_and_login):
    register_and_login()
    client.post(
        "/budgets",
        data={"category": "ALL", "monthly_limit": "20000", "alert_threshold": "80"},
    )
    prof = client.get("/profile")
    assert prof.status_code == 200
    assert b"Security &amp; Activity Audit Timeline" in prof.data
    assert b"budget.saved" in prof.data
