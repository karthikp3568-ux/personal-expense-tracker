"""Automated tests for Expense CRUD, validation, filtering, sorting, and pagination."""

from datetime import date
from app.models import transaction_model, user_model


def test_add_valid_expense_and_persistence(app, client, register_and_login, add_expense_record):
    register_and_login()
    resp = add_expense_record("450.75", "Groceries", "Fresh vegetables and milk")
    assert resp.status_code == 200
    assert b"Expense added successfully" in resp.data
    assert b"Fresh vegetables and milk" in resp.data

    with app.app_context():
        user = user_model.get_user_by_username("alice")
        rows = transaction_model.list_transactions(user["id"])
        assert len(rows) == 1
        assert float(rows[0]["amount"]) == 450.75
        assert rows[0]["category"] == "Groceries"


def test_invalid_expense_submissions_rejected(client, register_and_login):
    register_and_login()

    zero = client.post(
        "/expenses/add",
        data={
            "amount": "0",
            "category": "Food",
            "description": "Zero test",
            "transaction_date": date.today().isoformat(),
        },
    )
    assert zero.status_code == 400
    assert b"greater than zero" in zero.data

    neg = client.post(
        "/expenses/add",
        data={
            "amount": "-120.50",
            "category": "Food",
            "description": "Negative test",
            "transaction_date": date.today().isoformat(),
        },
    )
    assert neg.status_code == 400
    assert b"greater than zero" in neg.data

    bad_cat = client.post(
        "/expenses/add",
        data={
            "amount": "99.00",
            "category": "CryptoGambling",
            "description": "Unapproved category",
            "transaction_date": date.today().isoformat(),
        },
    )
    assert bad_cat.status_code == 400


def test_edit_and_delete_expense(app, client, register_and_login, add_expense_record):
    register_and_login()
    add_expense_record("250.00", "Food", "Lunch burger")

    with app.app_context():
        user = user_model.get_user_by_username("alice")
        tx_id = transaction_model.list_transactions(user["id"])[0]["id"]

    edit_resp = client.post(
        f"/expenses/{tx_id}/edit",
        data={
            "amount": "320.50",
            "category": "Rent",
            "description": "Updated description",
            "transaction_date": date.today().isoformat(),
        },
        follow_redirects=True,
    )
    assert edit_resp.status_code == 200
    assert b"Expense updated successfully" in edit_resp.data
    assert b"Updated description" in edit_resp.data

    del_resp = client.post(f"/expenses/{tx_id}/delete", follow_redirects=True)
    assert del_resp.status_code == 200
    assert b"Expense deleted successfully" in del_resp.data

    with app.app_context():
        user = user_model.get_user_by_username("alice")
        assert transaction_model.get_transaction_by_id(tx_id, user["id"]) is None


def test_month_year_category_search_and_sort_filters(
    client, register_and_login, add_expense_record
):
    register_and_login()
    add_expense_record("100.00", "Food", "January coffee", date(2025, 1, 10))
    add_expense_record("500.00", "Groceries", "March market", date(2025, 3, 15))
    add_expense_record("1200.00", "Rent", "March apartment rent", date(2026, 3, 1))

    # Filter by year 2025
    yr_resp = client.get("/expenses/history?year=2025")
    assert b"January coffee" in yr_resp.data
    assert b"March market" in yr_resp.data
    assert b"March apartment rent" not in yr_resp.data

    # Filter by month March & year 2026
    mo_resp = client.get("/expenses/history?year=2026&month=3")
    assert b"March apartment rent" in mo_resp.data
    assert b"March market" not in mo_resp.data

    # Search by description
    q_resp = client.get("/expenses/history?q=coffee")
    assert b"January coffee" in q_resp.data
    assert b"March market" not in q_resp.data

    # Category filter
    cat_resp = client.get("/expenses/history?category=Groceries")
    assert b"March market" in cat_resp.data
    assert b"January coffee" not in cat_resp.data

    # Sort descending by amount
    sort_resp = client.get("/expenses/history?sort=amount_desc")
    body = sort_resp.data.decode("utf-8")
    assert body.index("March apartment rent") < body.index("March market") < body.index("January coffee")


def test_history_pagination(client, register_and_login, add_expense_record):
    register_and_login()
    for i in range(1, 13):
        add_expense_record(10 * i, "Miscellaneous", f"Expense item {i:02d}", date(2026, 5, i))

    page1 = client.get("/expenses/history?page=1")
    page2 = client.get("/expenses/history?page=2")
    assert page1.status_code == 200
    assert page2.status_code == 200
    assert b"Page <strong>1</strong> of <strong>2</strong>" in page1.data
    assert b"Page <strong>2</strong> of <strong>2</strong>" in page2.data


def test_add_multiple_expenses_batch_and_atomic_validation(app, client, register_and_login):
    from werkzeug.datastructures import MultiDict

    register_and_login()
    today = date.today().isoformat()

    # Valid batch of 3 expenses (1 primary + 2 extra + 1 blank ignored row)
    payload = MultiDict(
        [
            ("amount", "150.00"),
            ("category", "Food"),
            ("description", "Batch Breakfast"),
            ("transaction_date", today),
            ("extra_amount", "450.50"),
            ("extra_category", "Groceries"),
            ("extra_description", "Batch Market"),
            ("extra_date", today),
            ("extra_amount", "80.00"),
            ("extra_category", "Transportation"),
            ("extra_description", "Batch Metro"),
            ("extra_date", today),
            ("extra_amount", ""),
            ("extra_category", "Food"),
            ("extra_description", ""),
            ("extra_date", today),
        ]
    )
    resp = client.post("/expenses/add", data=payload, follow_redirects=True)
    assert resp.status_code == 200
    assert b"Added 3 expenses successfully" in resp.data

    with app.app_context():
        uid = user_model.get_user_by_username("alice")["id"]
        rows = transaction_model.list_transactions(uid, limit=20)
        assert len(rows) == 3
        assert round(sum(float(r["amount"]) for r in rows), 2) == 680.50

    # Atomic validation: 1 invalid extra row blocks entire batch (0 new rows added)
    bad_payload = MultiDict(
        [
            ("amount", "200.00"),
            ("category", "Food"),
            ("description", "Should Not Save"),
            ("transaction_date", today),
            ("extra_amount", "-50.00"),
            ("extra_category", "Food"),
            ("extra_description", "Negative Row"),
            ("extra_date", today),
        ]
    )
    bad_resp = client.post("/expenses/add", data=bad_payload)
    assert bad_resp.status_code == 400
    assert b"Expense #2" in bad_resp.data

    with app.app_context():
        rows_after = transaction_model.list_transactions(uid, limit=20)
        assert len(rows_after) == 3
