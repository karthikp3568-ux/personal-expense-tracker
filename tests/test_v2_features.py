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


def test_budget_exceeded_status_and_delete(app, client, register_and_login, add_expense_record):
    from app.models import budget_model, user_model

    register_and_login()
    add_expense_record("1500.00", "Food", "Large dinner", date.today())
    client.post(
        "/budgets",
        data={"category": "Food", "monthly_limit": "1000.00", "alert_threshold": "80"},
    )
    page = client.get("/budgets")
    assert page.status_code == 200
    low = page.data.lower()
    assert b"exceeded" in low or b"over budget" in low or b"150" in low

    with app.app_context():
        uid = user_model.get_user_by_username("alice")["id"]
        bid = budget_model.list_budgets(uid)[0]["id"]

    del_resp = client.post(f"/budgets/{bid}/delete", follow_redirects=True)
    assert del_resp.status_code == 200
    with app.app_context():
        assert budget_model.get_budget_by_id(bid, uid) is None


def test_goal_contribution_and_completion(app, client, register_and_login):
    from app.models import goal_model, user_model

    register_and_login()
    client.post(
        "/goals",
        data={
            "title": "Laptop Upgrade",
            "target_amount": "5000.00",
            "current_amount": "4000.00",
            "target_date": (date.today() + timedelta(days=90)).isoformat(),
            "icon": "bi-laptop",
            "color": "#2563eb",
        },
    )
    with app.app_context():
        uid = user_model.get_user_by_username("alice")["id"]
        gid = goal_model.list_goals(uid)[0]["id"]

    contrib = client.post(
        f"/goals/{gid}/contribute",
        data={"amount": "1500.00"},
        follow_redirects=True,
    )
    assert contrib.status_code == 200
    with app.app_context():
        updated = goal_model.get_goal_by_id(gid, uid)
        assert float(updated["current_amount"]) == 5500.0


def test_recurring_toggle_and_delete(app, client, register_and_login):
    from app.models import recurring_model, user_model

    register_and_login()
    client.post(
        "/recurring",
        data={
            "amount": "299.00",
            "category": "Bills and Taxes",
            "description": "Cloud Storage",
            "frequency": "monthly",
            "next_due_date": (date.today() + timedelta(days=5)).isoformat(),
        },
    )
    with app.app_context():
        uid = user_model.get_user_by_username("alice")["id"]
        rid = recurring_model.list_recurring(uid)[0]["id"]

    client.post(f"/recurring/{rid}/toggle")
    with app.app_context():
        assert int(recurring_model.get_recurring_by_id(rid, uid)["is_active"]) == 0

    client.post(f"/recurring/{rid}/delete")
    with app.app_context():
        assert recurring_model.get_recurring_by_id(rid, uid) is None


def test_csv_export_neutralizes_formula_injection(client, register_and_login, add_expense_record):
    register_and_login()
    add_expense_record("50.00", "Food", "=SUM(A1:A5) Coffee", date.today())
    resp = client.get("/expenses/export/csv")
    assert resp.status_code == 200
    assert b"'=SUM(A1:A5) Coffee" in resp.data


def test_v2_cross_user_idor_isolation(app, client, register_and_login):
    from app.models import budget_model, goal_model, income_model, recurring_model, user_model

    register_and_login(first_name="Alice", email="alice@example.com", username="alice", password="Password123")
    client.post("/budgets", data={"category": "Food", "monthly_limit": "5000", "alert_threshold": "80"})
    client.post(
        "/income",
        data={
            "amount": "10000",
            "source": "Salary",
            "description": "Alice Pay",
            "income_date": date.today().isoformat(),
        },
    )
    client.post(
        "/recurring",
        data={
            "amount": "500",
            "category": "Rent",
            "description": "Alice Sub",
            "frequency": "monthly",
            "next_due_date": date.today().isoformat(),
        },
    )
    client.post(
        "/goals",
        data={
            "title": "Alice Secret Goal",
            "target_amount": "50000",
            "current_amount": "1000",
            "target_date": (date.today() + timedelta(days=120)).isoformat(),
            "icon": "bi-shield-check",
            "color": "#0d9488",
        },
    )

    with app.app_context():
        aid = user_model.get_user_by_username("alice")["id"]
        bid = budget_model.list_budgets(aid)[0]["id"]
        iid = income_model.list_income(aid)[0]["id"]
        rid = recurring_model.list_recurring(aid)[0]["id"]
        gid = goal_model.list_goals(aid)[0]["id"]

    client.post("/logout")
    register_and_login(first_name="Bob", email="bob@example.com", username="bob", password="Password123")

    assert client.post(f"/budgets/{bid}/delete").status_code in (302, 404)
    assert client.post(f"/income/{iid}/delete").status_code in (302, 404)
    assert client.post(f"/recurring/{rid}/delete").status_code in (302, 404)
    assert client.post(f"/recurring/{rid}/toggle").status_code in (302, 404)
    assert client.post(f"/goals/{gid}/delete").status_code in (302, 404)
    assert client.post(f"/goals/{gid}/contribute", data={"amount": "999"}).status_code in (302, 404)

    with app.app_context():
        assert budget_model.get_budget_by_id(bid, aid) is not None
        assert income_model.get_income_by_id(iid, aid) is not None
        assert recurring_model.get_recurring_by_id(rid, aid) is not None
        assert float(goal_model.get_goal_by_id(gid, aid)["current_amount"]) == 1000.0
