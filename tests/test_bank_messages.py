"""Tests for reading bank messages. All accounts, names, and references are made up."""

import re
from datetime import timedelta
from decimal import Decimal
import pytest
from app.db import fetch_all
from app.models import bank_message_model, notification_model, transaction_model, user_model
from app.services import bank_message_service as service
from app.services import lend_service
from app.services.bank_message_parser import display_name, parse


def sbi(payee, amount="250.00", ref="000000000001", day=None):
    when = (day or service.today_in_india()).strftime("%d%b%y")
    return (
        f"Dear UPI user A/C X1234 debited by {amount} on date {when} trf to {payee} "
        f"Refno {ref} If not u? call-1800111109 for other services-18001234-SBI"
    )


def sbi_credit(payee, amount="500", ref="000000000002"):
    when = service.today_in_india().strftime("%d%b%y")
    return (
        f"Dear SBI User, your A/c X1234-credited by Rs.{amount} on {when} "
        f"transfer from {payee} Ref No {ref} -SBI"
    )


@pytest.fixture()
def user_id(app, client):
    with app.app_context():
        new_id = user_model.create_user("Asha", "Rao", "asha@example.com", "asha", "not-used")
        user_model.create_user("Other", "Person", "other@example.com", "other", "not-used")
    with client.session_transaction() as sess:
        sess["user_id"] = new_id
    return new_id


@pytest.fixture()
def inside(app, user_id):
    with app.app_context():
        yield user_id


def expenses(user_id):
    rows = transaction_model.list_transactions(user_id, limit=100, offset=0)
    return sorted((r["description"], float(r["amount"]), r["category"]) for r in rows)


@pytest.mark.parametrize("text, expected", [
    ("Dear UPI user A/C X1234 debited by 2500.00 on date 21Dec26 trf to GROWW INVEST TEC "
     "Refno 000000000001 If not u? call-1800111109 for other services-18001234-SBI",
     ("paid", "2500.00", "2026-12-21", "GROWW INVEST TEC", "000000000001")),
    ("Dear SBI User, your A/c X1234-credited by Rs.500 on 21Dec26 transfer from RAHUL K "
     "Ref No 000000000002 -SBI",
     ("received", "500.00", "2026-12-21", "RAHUL K", "000000000002")),
    ("Rs.250.00 debited from A/c XX1234 on 29-12-26 to VPA swiggy@ybl. UPI Ref 000000000003. "
     "Avl Bal Rs.9,000.00", ("paid", "250.00", "2026-12-29", "swiggy@ybl", "000000000003")),
    ("Sent Rs.1,250.50 From HDFC Bank A/C *1234 To D MART On 29/12/26 Ref 000000000004 Not You?",
     ("paid", "1250.50", "2026-12-29", "D MART", "000000000004")),
    ("ICICI Bank Acct XX123 debited for Rs 250.00 on 29-Dec-26; SWIGGY credited. "
     "UPI:000000000006.", ("paid", "250.00", "2026-12-29", "SWIGGY", "000000000006")),
    ("INR 250.00 debited A/c no. XX1234 29-12-26, 10:20:30 UPI/P2M/000000000007/SWIGGY Not you?",
     ("paid", "250.00", "2026-12-29", "SWIGGY", "000000000007")),
    ("Avl Bal Rs 900. Rs.40 paid from A/C XX1234 on 29-12-26 to ANNA CANTEEN, UPI Ref "
     "000000000010. Never share OTP or PIN",
     ("paid", "40.00", "2026-12-29", "ANNA CANTEEN", "000000000010")),
    ("Rs.899 spent on your SBI Credit Card ending 1234 at MYNTRA on 29/12/26.",
     ("paid", "899.00", "2026-12-29", "MYNTRA", None)),
    ("Your A/c X1234 is credited with INR 45,000.00 on 2026-12-01 by NEFT from ACME PVT LTD. "
     "Avl balance INR 50,000", ("received", "45000.00", "2026-12-01", "ACME PVT LTD", None)),
])
def test_reads_common_bank_formats(text, expected):
    p = parse(text)
    assert (p["direction"], str(p["amount"]), str(p["date"]), p["payee"], p["reference"]) == expected


@pytest.mark.parametrize("text", [
    "123456 is OTP for txn of Rs 250 at SWIGGY on your SBI card. Do not share OTP",
    "UPI payment of Rs 250 to SWIGGY from A/c X1234 failed",
    "Rahul has requested money Rs 500 on UPI",
    "Rs 199 will be debited from your A/c on 30-12-26 for NETFLIX",
    "Your card bill of Rs 500 is due on 30-12-26",
    "Avl Bal in A/c X1234 is Rs 900",
    "Get upto Rs 5000 credited to your account. Apply now",
    "Lunch tomorrow? I paid Rs 200", "", None,
])
def test_ignores_everything_that_is_not_a_completed_payment(text):
    assert parse(text) is None


def test_phone_numbers_in_upi_ids_are_hidden():
    assert display_name("9876543210@ybl") == "UPI ending 3210"
    assert display_name("rahul.k@okaxis") == "Rahul K"


def test_known_shop_is_added_once(inside):
    assert service.receive(inside, sbi("SWIGGY")) == "saved"
    assert service.receive(inside, sbi("SWIGGY")) == "repeat"
    assert service.receive(inside, sbi("SWIGGY", ref="000000000009")) == "saved"
    assert expenses(inside) == [("Swiggy", 250.0, "Food")] * 2


def test_unknown_payee_waits_and_then_is_learned(inside):
    assert service.receive(inside, sbi("MOHAN R")) == "pending"
    assert expenses(inside) == []
    waiting = bank_message_model.list_pending(inside)[0]
    service.resolve(inside, waiting["id"], "Rent", "", remember=True)
    assert expenses(inside) == [("Mohan R", 250.0, "Rent")]
    assert service.receive(inside, sbi("Mohan  R", "300.00", "000000000003")) == "saved"
    with pytest.raises(ValueError, match="already handled"):
        service.resolve(inside, waiting["id"], "Rent", "")
    assert len(expenses(inside)) == 2


def test_dont_count_is_remembered_and_can_be_forgotten(inside):
    assert service.receive(inside, sbi("GROWW INVEST TEC", "2500.00")) == "pending"
    waiting = bank_message_model.list_pending(inside)[0]
    service.resolve(inside, waiting["id"], "skip", "", remember=True)
    assert service.receive(inside, sbi("GROWW INVEST TEC", ref="000000000003")) == "skipped"
    service.forget(inside, waiting["id"])
    assert service.receive(inside, sbi("GROWW INVEST TEC", ref="000000000004")) == "pending"
    assert expenses(inside) == []


def test_same_amount_typed_by_hand_is_not_counted_twice(inside):
    today = service.today_in_india()
    transaction_model.create_transaction(inside, Decimal("250.00"), "Food", "lunch", today)
    assert service.receive(inside, sbi("SWIGGY")) == "pending"
    assert "already added" in bank_message_model.list_pending(inside)[0]["reason"]


@pytest.mark.parametrize("days", [3, -500])
def test_wrong_looking_date_is_checked(inside, days):
    day = service.today_in_india() + timedelta(days=days)
    assert service.receive(inside, sbi("SWIGGY", day=day)) == "pending"


def test_received_money_as_income_or_payback(inside):
    lend_service.add_entry(inside, "Rahul", lend_service.LENT, 300)
    assert service.receive(inside, sbi_credit("RAHUL")) == "pending"
    waiting = bank_message_model.list_pending(inside)[0]
    service.resolve(inside, waiting["id"], "lend", "Rahul")
    # 300 clears what Rahul owed; the extra 200 is now owed to Rahul
    assert lend_service.find_person(inside, "Rahul")["balance"] == Decimal("-200.00")

    assert service.receive(inside, sbi("RAHUL", "200", "000000000005")) == "pending"
    waiting = bank_message_model.list_pending(inside)[0]
    service.resolve(inside, waiting["id"], "lend", "Rahul")
    assert lend_service.find_person(inside, "Rahul")["balance"] == 0

    service.receive(inside, sbi_credit("ACME", "900", "000000000006"))
    waiting = bank_message_model.list_pending(inside)[0]
    with pytest.raises(ValueError):
        service.resolve(inside, waiting["id"], "Food", "")
    service.resolve(inside, waiting["id"], "Salary", "")
    rows = fetch_all("SELECT amount, source FROM income WHERE user_id = %s", (inside,))
    assert [(float(r["amount"]), r["source"]) for r in rows] == [(900.0, "Salary")]


def test_message_text_and_account_are_not_stored(inside):
    service.receive(inside, sbi("9876543210@ybl", ref="000000000777"))
    stored = str(fetch_all("SELECT * FROM bank_payments WHERE user_id = %s", (inside,)))
    for secret in ("000000000777", "9876543210", "X1234", "Dear UPI"):
        assert secret not in stored


def test_paste_check_and_edit_pages(app, client, user_id, monkeypatch):
    app.config["WTF_CSRF_ENABLED"] = False
    text = "\r\n\r\n".join([sbi("SWIGGY"), sbi("MOHAN R", ref="000000000003"), "hello"])
    page = client.post("/bank-messages/paste", data={"messages": text}, follow_redirects=True)
    assert b"1 added, 1 to check below, 1 not a completed payment" in page.data
    assert b"Please check (1)" in page.data and b"Paid to Mohan R" in page.data

    with app.app_context():
        waiting = bank_message_model.list_pending(user_id)[0]["id"]
        saved = bank_message_model.list_recent(user_id)[0]["transaction_id"]
    page = client.post(
        f"/bank-messages/{waiting}", data={"choice": "Rent", "name": "Room"}, follow_redirects=True
    )
    assert b"Payment saved" in page.data

    # Correcting the category once teaches the tracker
    client.post(f"/expenses/{saved}/edit", data={
        "amount": "250", "category": "Groceries", "description": "Swiggy",
        "transaction_date": service.today_in_india().isoformat(),
    })
    client.post("/bank-messages/paste", data={"messages": sbi("SWIGGY", "99", "000000000004")})
    with app.app_context():
        assert ("Swiggy", 99.0, "Groceries") in expenses(user_id)


def test_phone_link_works_until_replaced(app, client, user_id):
    app.config["WTF_CSRF_ENABLED"] = False
    page = client.post("/bank-messages/link")
    assert page.headers["Cache-Control"] == "no-store"
    path = re.search(r"/hooks/bank-message/[\w-]+", page.get_data(as_text=True)).group(0)
    app.config["WTF_CSRF_ENABLED"] = True
    phone = app.test_client()  # not signed in

    def send(text):
        return phone.post(path, data=text.encode(), content_type="text/plain")

    assert send(sbi("SWIGGY")).get_json() == {"status": "saved"}
    assert send(sbi("SWIGGY")).get_json() == {"status": "repeat"}
    assert send(sbi("MOHAN R", ref="000000000003")).get_json() == {"status": "pending"}
    assert send("123456 is OTP for Rs 5 on your card").get_json() == {"status": "ignored"}
    assert send("x" * 9000).status_code == 413
    assert phone.get(path).status_code == 405
    with app.app_context():
        assert notification_model.count_unread(user_id) == 1
        waiting = bank_message_model.list_pending(user_id)[0]["id"]
        service.resolve(user_id, waiting, "Rent", "")
        assert notification_model.count_unread(user_id) == 0
        assert path.rsplit("/", 1)[1] not in str(fetch_all("SELECT * FROM message_links"))
        service.create_link_token(user_id)
    assert send(sbi("SWIGGY", ref="000000000008")).status_code == 404


def test_other_users_payments_are_private(app, client, user_id):
    app.config["WTF_CSRF_ENABLED"] = False
    with app.app_context():
        other = user_model.get_user_by_username("other")["id"]
        service.receive(other, sbi("SECRET PERSON"))
        payment_id = bank_message_model.list_pending(other)[0]["id"]
    assert b"Secret Person" not in client.get("/bank-messages").data
    assert client.post(f"/bank-messages/{payment_id}", data={"choice": "Food"}).status_code == 404
    assert client.post(f"/bank-messages/{payment_id}/forget").status_code == 404


def test_pages_need_login_and_csrf(app, client, user_id):
    app.config["WTF_CSRF_ENABLED"] = True
    assert client.post("/bank-messages/paste", data={"messages": "x"}).status_code == 400
    with client.session_transaction() as sess:
        sess.clear()
    assert client.get("/bank-messages").status_code == 302
