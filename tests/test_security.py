"""Automated security tests: protected routes, IDOR user isolation, and health check."""

from app.models import transaction_model, user_model


def test_protected_routes_redirect_when_logged_out(client):
    for path in ["/dashboard", "/expenses/add", "/expenses/history", "/analytics", "/profile"]:
        resp = client.get(path)
        assert resp.status_code == 302
        assert "/login" in resp.headers.get("Location", "")


def test_strict_user_data_isolation_idor_prevention(
    app, client, register_and_login, add_expense_record
):
    # User A creates a private expense
    register_and_login(
        first_name="Alice",
        email="alice@example.com",
        username="alice",
        password="Password123",
    )
    add_expense_record("999.99", "Rent", "Alice private rent")

    with app.app_context():
        alice = user_model.get_user_by_username("alice")
        alice_tx_id = transaction_model.list_transactions(alice["id"])[0]["id"]

    client.post("/logout")

    # User B logs in and attempts to access/edit/delete Alice's record
    register_and_login(
        first_name="Bob",
        email="bob@example.com",
        username="bob",
        password="Password123",
    )

    history = client.get("/expenses/history")
    assert b"Alice private rent" not in history.data

    get_edit = client.get(f"/expenses/{alice_tx_id}/edit")
    assert get_edit.status_code == 404

    post_edit = client.post(
        f"/expenses/{alice_tx_id}/edit",
        data={
            "amount": "1.00",
            "category": "Food",
            "description": "Hijacked!",
            "transaction_date": "2026-01-01",
        },
    )
    assert post_edit.status_code == 404

    post_del = client.post(f"/expenses/{alice_tx_id}/delete")
    assert post_del.status_code == 404

    # Verify Alice's record remains completely untouched
    with app.app_context():
        tx = transaction_model.get_transaction_by_id(alice_tx_id, alice["id"])
        assert tx is not None
        assert tx["description"] == "Alice private rent"
        assert float(tx["amount"]) == 999.99


def test_health_endpoint(client):
    resp = client.get("/health")
    assert resp.status_code == 200
    payload = resp.get_json()
    assert payload["status"] == "healthy"
    assert payload["database"] == "connected"
