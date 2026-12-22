"""Automated tests for User Authentication & Profile module."""

from app.models import user_model
from app.services import auth_service


def test_user_registration_and_password_hashing(app, client):
    resp = client.post(
        "/register",
        data={
            "first_name": "Karthik",
            "last_name": "Rao",
            "email": "karthik@example.com",
            "username": "karthik_rao",
            "password": "Password123",
            "confirm_password": "Password123",
        },
        follow_redirects=True,
    )
    assert resp.status_code == 200
    assert b"Account created successfully" in resp.data

    with app.app_context():
        user = user_model.get_user_by_email("karthik@example.com")
        assert user is not None
        assert user["username"] == "karthik_rao"
        assert user["password_hash"] != "Password123"
        assert user["password_hash"].startswith(("scrypt:", "pbkdf2:"))


def test_duplicate_email_and_username_rejected(client):
    payload = {
        "first_name": "Alice",
        "last_name": "Dev",
        "email": "alice@example.com",
        "username": "alicedev",
        "password": "Password123",
        "confirm_password": "Password123",
    }
    first = client.post("/register", data=payload)
    assert first.status_code == 302

    dup_email = dict(payload, username="alice_other")
    resp_email = client.post("/register", data=dup_email)
    assert resp_email.status_code == 400
    assert b"email address already exists" in resp_email.data

    dup_user = dict(payload, email="other@example.com")
    resp_user = client.post("/register", data=dup_user)
    assert resp_user.status_code == 400
    assert b"username is already taken" in resp_user.data


def test_mismatched_password_and_weak_password_rejected(client):
    resp = client.post(
        "/register",
        data={
            "first_name": "Bob",
            "last_name": "Test",
            "email": "bob@example.com",
            "username": "bobtest",
            "password": "Password123",
            "confirm_password": "DifferentPassword1",
        },
    )
    assert resp.status_code == 400
    assert b"Passwords must match" in resp.data

    weak = client.post(
        "/register",
        data={
            "first_name": "Bob",
            "last_name": "Test",
            "email": "bob@example.com",
            "username": "bobtest",
            "password": "onlyletters",
            "confirm_password": "onlyletters",
        },
    )
    assert weak.status_code == 400
    assert b"letter and one number" in weak.data


def test_login_valid_and_invalid_and_logout(client, register_and_login):
    register_and_login(username="john", email="john@example.com", password="Password123")
    client.post("/logout", follow_redirects=True)

    bad = client.post(
        "/login",
        data={"identifier": "john", "password": "WrongPassword1"},
    )
    assert bad.status_code == 401
    assert b"Invalid username/email or password" in bad.data

    ok = client.post(
        "/login",
        data={"identifier": "john@example.com", "password": "Password123"},
        follow_redirects=True,
    )
    assert ok.status_code == 200
    assert b"Financial Dashboard" in ok.data

    out = client.post("/logout", follow_redirects=True)
    assert out.status_code == 200
    assert b"signed out safely" in out.data


def test_password_reset_token_flow(app, client, register_and_login):
    register_and_login(email="reset@example.com", username="resetuser", password="OldPassword1")
    client.post("/logout")

    with app.app_context():
        user = user_model.get_user_by_email("reset@example.com")
        token = auth_service.generate_reset_token(user["id"], user["email"])

    get_reset = client.get(f"/reset-password/{token}")
    assert get_reset.status_code == 200

    post_reset = client.post(
        f"/reset-password/{token}",
        data={"password": "NewPassword99", "confirm_password": "NewPassword99"},
        follow_redirects=True,
    )
    assert post_reset.status_code == 200
    assert b"password has been reset" in post_reset.data

    login_new = client.post(
        "/login",
        data={"identifier": "resetuser", "password": "NewPassword99"},
        follow_redirects=True,
    )
    assert login_new.status_code == 200
    assert b"Financial Dashboard" in login_new.data


def test_profile_change_password(client, register_and_login):
    register_and_login(username="profuser", email="prof@example.com", password="Password123")
    resp = client.post(
        "/profile/change-password",
        data={
            "current_password": "Password123",
            "new_password": "UpdatedPassword9",
            "confirm_password": "UpdatedPassword9",
        },
        follow_redirects=True,
    )
    assert resp.status_code == 200
    assert b"updated successfully" in resp.data


def test_demo_account_test_run_button_and_idempotent_seed(app, client):
    from app.models import transaction_model, user_model

    landing = client.get("/")
    assert landing.status_code == 200
    assert b"Demo Account Test Run" in landing.data

    login_page = client.get("/login")
    assert login_page.status_code == 200
    assert b"Demo Account Test Run" in login_page.data

    resp1 = client.post("/demo-login", follow_redirects=True)
    assert resp1.status_code == 200
    assert b"Financial Dashboard" in resp1.data

    with app.app_context():
        uid = user_model.get_user_by_username("demo")["id"]
        count1 = int(transaction_model.get_user_lifetime_stats(uid)["tx_count"])
        assert count1 >= 10

    client.post("/logout")
    resp2 = client.post("/demo-login", follow_redirects=True)
    assert resp2.status_code == 200
    with app.app_context():
        count2 = int(transaction_model.get_user_lifetime_stats(uid)["tx_count"])
        assert count2 == count1

    app.config["DEMO_LOGIN_ENABLED"] = False
    try:
        disabled = client.post("/demo-login")
        assert disabled.status_code == 403
    finally:
        app.config["DEMO_LOGIN_ENABLED"] = True


def test_demo_fresh_account_starts_at_zero_and_resets(app, client, add_expense_record):
    from app.models import transaction_model, user_model

    # Seed preloaded demo first to verify isolation
    client.post("/demo-login", follow_redirects=True)
    with app.app_context():
        demo_uid = user_model.get_user_by_username("demo")["id"]
        demo_count = int(transaction_model.get_user_lifetime_stats(demo_uid)["tx_count"])
        assert demo_count >= 10
    client.post("/logout")

    assert b"Start Fresh Demo (Zero Data)" in client.get("/").data
    assert b"Start Fresh Demo (Zero Data)" in client.get("/login").data

    r1 = client.post("/demo-fresh-login", follow_redirects=True)
    assert r1.status_code == 200
    assert b"0.00" in r1.data

    with app.app_context():
        fresh_uid = user_model.get_user_by_username("demo_fresh")["id"]
        assert int(transaction_model.get_user_lifetime_stats(fresh_uid)["tx_count"]) == 0

    add_expense_record("250.00", "Food", "First progressive expense")
    with app.app_context():
        assert int(transaction_model.get_user_lifetime_stats(fresh_uid)["tx_count"]) == 1

    # Re-entering Fresh Demo resets only demo_fresh back to 0, leaving demo untouched
    client.post("/logout")
    client.post("/demo-fresh-login", follow_redirects=True)
    with app.app_context():
        assert int(transaction_model.get_user_lifetime_stats(fresh_uid)["tx_count"]) == 0
        assert int(transaction_model.get_user_lifetime_stats(demo_uid)["tx_count"]) == demo_count
