"""Automated tests for v3.0 expansion features and authorization."""

import io
from datetime import date, timedelta
from PIL import Image


def _make_png_bytes():
    buf = io.BytesIO()
    img = Image.new("RGB", (64, 64), color=(37, 99, 235))
    img.save(buf, format="PNG")
    buf.seek(0)
    return buf


def test_subscriptions_crud_totals_and_isolation(app, client, register_and_login):
    from app.models import subscription_model, user_model

    register_and_login(username="alice", email="alice@example.com")
    due = (date.today() + timedelta(days=3)).isoformat()

    add_resp = client.post(
        "/subscriptions",
        data={
            "name": "Netflix UHD",
            "category": "Bills and Taxes",
            "price": "649.00",
            "billing_cycle": "monthly",
            "renewal_date": due,
            "notes": "Family plan",
        },
        follow_redirects=True,
    )
    assert add_resp.status_code == 200
    assert b"Netflix UHD" in add_resp.data

    client.post(
        "/subscriptions",
        data={
            "name": "Domain Renewal",
            "category": "Household",
            "price": "1200.00",
            "billing_cycle": "yearly",
            "renewal_date": (date.today() + timedelta(days=60)).isoformat(),
        },
    )

    with app.app_context():
        uid = user_model.get_user_by_username("alice")["id"]
        subs = subscription_model.list_subscriptions(uid)
        totals = subscription_model.compute_subscription_totals(subs)
        assert totals["active_count"] == 2
        assert round(totals["monthly_cost"], 2) == 749.0
        assert round(totals["yearly_cost"], 2) == 8988.0
        assert totals["upcoming_count"] == 1
        sid = subs[0]["id"]

    client.post(f"/subscriptions/{sid}/toggle")
    with app.app_context():
        assert subscription_model.get_subscription_by_id(sid, uid)["status"] == "cancelled"

    # Cross-user IDOR isolation
    client.post("/logout")
    register_and_login(username="bob", email="bob@example.com")
    assert client.post(f"/subscriptions/{sid}/delete").status_code in (302, 404)
    with app.app_context():
        assert subscription_model.get_subscription_by_id(sid, uid) is not None


def test_notification_center_thresholds_and_read_flow(
    app, client, register_and_login, add_expense_record
):
    register_and_login()
    add_expense_record("920.00", "Food", "Monthly dining", date.today())
    client.post(
        "/budgets",
        data={"category": "Food", "monthly_limit": "1000.00", "alert_threshold": "75"},
    )
    client.post(
        "/subscriptions",
        data={
            "name": "Cloud Music",
            "category": "Bills and Taxes",
            "price": "199.00",
            "billing_cycle": "monthly",
            "renewal_date": (date.today() + timedelta(days=2)).isoformat(),
        },
    )

    page = client.get("/notifications")
    assert page.status_code == 200
    assert b"90%" in page.data or b"Food" in page.data
    assert b"Cloud Music" in page.data

    unread = client.get("/notifications/api/unread").get_json()["unread_count"]
    assert unread >= 2

    # Idempotent refresh does not duplicate alerts
    client.post("/notifications/refresh")
    unread_after = client.get("/notifications/api/unread").get_json()["unread_count"]
    assert unread_after == unread

    client.post("/notifications/read-all")
    assert client.get("/notifications/api/unread").get_json()["unread_count"] == 0


def test_shared_expenses_equal_custom_settlements_and_auth(app, client, register_and_login):
    from app.models import shared_model, user_model

    register_and_login(first_name="Alice", email="alice@example.com", username="alice")
    g_resp = client.post(
        "/shared",
        data={"name": "Goa Trip", "description": "Beach weekend"},
        follow_redirects=True,
    )
    assert g_resp.status_code == 200
    assert b"Goa Trip" in g_resp.data

    with app.app_context():
        aid = user_model.get_user_by_username("alice")["id"]
        gid = shared_model.list_user_groups(aid)[0]["id"]

    # Add non-registered friend
    client.post(
        f"/shared/{gid}/members",
        data={"display_name": "Charlie", "email": "charlie@example.com"},
    )
    with app.app_context():
        members = shared_model.list_members(gid)
        assert len(members) == 2
        alice_mid = members[0]["id"]
        charlie_mid = members[1]["id"]

    # Equal split 100.00 -> 50.00 each
    exp = client.post(
        f"/shared/{gid}/expenses",
        data={
            "description": "Hotel Room",
            "category": "Vacations",
            "amount": "100.00",
            "split_type": "equal",
            "paid_by_member_id": str(alice_mid),
            "expense_date": date.today().isoformat(),
        },
        follow_redirects=True,
    )
    assert exp.status_code == 200
    assert b"Hotel Room" in exp.data

    from app.services import shared_service

    with app.app_context():
        bal = shared_service.compute_group_balances(gid)
        assert len(bal["simplified_debts"]) == 1
        assert bal["simplified_debts"][0]["amount"] == 50.0

    # Settle up 50.00
    client.post(
        f"/shared/{gid}/settlements",
        data={
            "from_member_id": str(charlie_mid),
            "to_member_id": str(alice_mid),
            "amount": "50.00",
            "settled_date": date.today().isoformat(),
            "note": "UPI settled",
        },
    )
    with app.app_context():
        bal_after = shared_service.compute_group_balances(gid)
        assert bal_after["simplified_debts"] == []

    # Unauthorized non-member Bob must get 403
    client.post("/logout")
    register_and_login(first_name="Bob", email="bob@example.com", username="bob")
    assert client.get(f"/shared/{gid}").status_code == 403
    assert client.post(f"/shared/{gid}/delete").status_code == 403


def test_finance_assistant_answers_real_queries(client, register_and_login, add_expense_record):
    register_and_login()
    today = date.today()
    add_expense_record("750.00", "Food", "Restaurant", today)
    add_expense_record("2500.00", "Rent", "Apartment", today)
    client.post(
        "/income",
        data={
            "amount": "10000.00",
            "source": "Salary",
            "description": "Salary",
            "income_date": today.isoformat(),
        },
    )
    client.post(
        "/budgets",
        data={"category": "ALL", "monthly_limit": "5000.00", "alert_threshold": "80"},
    )

    assert client.get("/assistant").status_code == 200

    for q, expected in [
        ("How much did I spend this month?", "3,250.00"),
        ("What is my highest expense category?", "Rent"),
        ("How much did I spend on food?", "750.00"),
        ("How much budget remains?", "1,750.00"),
        ("How much have I saved this year?", "6,750.00"),
    ]:
        r = client.post("/assistant/api/ask", json={"question": q})
        assert r.status_code == 200
        ans = r.get_json()["answer"]
        assert expected in ans, f"Query '{q}' returned unexpected answer: {ans}"


def test_receipt_scan_and_confirm_creates_expense(client, register_and_login):
    register_and_login()
    assert client.get("/receipts/scan").status_code == 200

    # Reject non-image extension
    bad = client.post(
        "/receipts/scan",
        data={"receipt_image": (io.BytesIO(b"not an image"), "malware.exe")},
        content_type="multipart/form-data",
    )
    assert bad.status_code == 400

    # Valid PNG triggers review form (honest OCR warning if Tesseract absent)
    scan = client.post(
        "/receipts/scan",
        data={"receipt_image": (_make_png_bytes(), "swiggy_2026-12-10_450.50.png")},
        content_type="multipart/form-data",
    )
    assert scan.status_code == 200
    assert b"450.50" in scan.data

    # Confirm creates real expense
    conf = client.post(
        "/receipts/confirm",
        data={
            "merchant": "Swiggy Order",
            "amount": "450.50",
            "category": "Food",
            "transaction_date": date.today().isoformat(),
            "description": "Swiggy dinner receipt",
        },
        follow_redirects=True,
    )
    assert conf.status_code == 200
    assert b"Swiggy dinner receipt" in conf.data


def test_excel_and_pdf_exports_return_valid_binaries(client, register_and_login, add_expense_record):
    register_and_login()
    add_expense_record("1234.50", "Groceries", "Monthly basket", date.today())

    xlsx = client.get("/expenses/export/xlsx")
    assert xlsx.status_code == 200
    assert xlsx.data.startswith(b"PK\x03\x04")

    pdf = client.get("/expenses/export/pdf")
    assert pdf.status_code == 200
    assert pdf.data.startswith(b"%PDF-")


def test_advanced_settings_currency_export_and_account_deletion(app, client, register_and_login):
    from app.models import user_model

    register_and_login(username="settuser", email="sett@example.com", password="Password123")
    assert client.get("/settings").status_code == 200

    pref = client.post(
        "/settings/preferences",
        data={
            "currency_symbol": "$",
            "theme": "dark",
            "notify_budget": "y",
            "notify_recurring": "y",
            "notify_subscriptions": "y",
            "notify_goals": "y",
            "notify_summary": "y",
        },
        follow_redirects=True,
    )
    assert pref.status_code == 200

    export = client.get("/settings/export-data")
    assert export.status_code == 200
    payload = export.get_json()
    assert payload["user"]["username"] == "settuser"
    assert payload["settings"]["currency_symbol"] == "$"

    # Reject wrong confirmation word
    bad_del = client.post(
        "/settings/delete-account",
        data={"confirm_text": "NOPE", "password": "Password123"},
    )
    assert bad_del.status_code == 400

    # Valid deletion removes account
    ok_del = client.post(
        "/settings/delete-account",
        data={"confirm_text": "DELETE", "password": "Password123"},
        follow_redirects=True,
    )
    assert ok_del.status_code == 200
    with app.app_context():
        assert user_model.get_user_by_username("settuser") is None
