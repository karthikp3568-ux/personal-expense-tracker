"""Tests for Lend & Borrow and for adding entries by voice or text."""

from datetime import date, timedelta
import pytest
from app.models import debt_model, transaction_model, user_model
from app.services import assistant_service, lend_service

TODAY = date(2025, 12, 17)  # a Wednesday


@pytest.fixture()
def user_id(app, client):
    """Create a signed-in user directly, which keeps the many sentence tests fast."""
    with app.app_context():
        new_id = user_model.create_user(
            first_name="Alice", last_name="Smith", email="alice@example.com",
            username="alice", password_hash="not-used",
        )
    with client.session_transaction() as sess:
        sess["user_id"] = new_id
    return new_id


@pytest.fixture()
def say(app, user_id):
    """Say sentences to the assistant, returning the reply to the last one."""

    def _say(*sentences):
        with app.app_context():
            for sentence in sentences:
                reply = assistant_service.answer_question(user_id, sentence, "₹", TODAY)
            return reply

    return _say


@pytest.fixture()
def expenses(app, user_id):
    def _rows():
        with app.app_context():
            rows = transaction_model.list_transactions(user_id, limit=100, offset=0)
            return sorted(
                (float(r["amount"]), r["category"], r["description"], r["transaction_date"])
                for r in rows
            )

    return _rows


@pytest.fixture()
def balances(app, user_id):
    def _rows():
        with app.app_context():
            return {p["name"]: float(p["balance"]) for p in lend_service.get_people(user_id)}

    return _rows


def _add(client, kind, name, amount, **extra):
    data = {"kind": kind, "person_name": name, "amount": amount,
            "entry_date": date.today().isoformat(), **extra}
    return client.post("/lend-borrow/add", data=data, follow_redirects=True)


# --- Lend & Borrow page ---------------------------------------------------------


def test_same_name_adds_up_and_can_be_settled(client, user_id, balances):
    _add(client, "lent", "Kiran", "100")
    page = _add(client, "lent", "  kiran ", "100").get_data(as_text=True)
    assert "Kiran owes you" in page and "200.00" in page
    assert balances() == {"Kiran": 200.0}

    client.post("/lend-borrow/settle", data={"person_name": "KIRAN", "amount": "50"})
    assert balances() == {"Kiran": 150.0}
    page = client.post(
        "/lend-borrow/settle", data={"person_name": "Kiran", "amount": "150"}, follow_redirects=True
    ).get_data(as_text=True)
    assert "All settled with Kiran" in page and "All clear" in page
    assert balances() == {"Kiran": 0.0}


def test_borrowed_money_is_netted_and_paid_back(client, user_id, balances):
    _add(client, "borrowed", "Ravi", "500")
    _add(client, "lent", "Ravi", "200")
    assert balances() == {"Ravi": -300.0}
    assert "You owe Ravi" in client.get("/lend-borrow").get_data(as_text=True)
    client.post("/lend-borrow/settle", data={"person_name": "Ravi", "amount": "300"})
    assert balances() == {"Ravi": 0.0}


def test_settle_rejects_too_much_and_unknown_people(client, user_id, balances):
    _add(client, "lent", "Kiran", "100")
    for name, amount in (("Kiran", "101"), ("Kiran", "0"), ("Kiran", "-5"), ("Nobody", "10")):
        client.post("/lend-borrow/settle", data={"person_name": name, "amount": amount})
    assert balances() == {"Kiran": 100.0}


def test_invalid_entries_are_rejected(client, user_id, balances):
    tomorrow = (date.today() + timedelta(days=1)).isoformat()
    assert _add(client, "lent", "", "100").status_code == 400
    assert _add(client, "lent", "Kiran", "0").status_code == 400
    assert _add(client, "stolen", "Kiran", "10").status_code == 400
    assert _add(client, "lent", "Kiran", "10", entry_date=tomorrow).status_code == 400
    assert balances() == {}


def test_repaid_loan_cannot_be_removed_before_its_repayment(app, client, user_id, balances):
    _add(client, "lent", "Kiran", "100")
    client.post("/lend-borrow/settle", data={"person_name": "Kiran", "amount": "100"})
    with app.app_context():
        lent, back = [r["id"] for r in debt_model.list_entries(user_id)]
    client.post(f"/lend-borrow/{lent}/delete")
    assert balances() == {"Kiran": 0.0}
    client.post(f"/lend-borrow/{back}/delete")
    assert balances() == {"Kiran": 100.0}
    client.post(f"/lend-borrow/{lent}/delete")
    assert balances() == {}


def test_entries_are_private_to_their_owner(app, client, user_id, register_and_login, balances):
    _add(client, "lent", "Kiran", "100")
    with app.app_context():
        entry_id = debt_model.list_entries(user_id)[0]["id"]
    client.post("/logout")
    assert client.get("/lend-borrow").status_code == 302
    register_and_login(email="bob@example.com", username="bob")
    assert "Kiran owes you" not in client.get("/lend-borrow").get_data(as_text=True)
    assert client.post(f"/lend-borrow/{entry_id}/delete").status_code == 404
    undo = client.post("/assistant/api/undo", json={"created": [{"type": "debt", "id": entry_id}]})
    assert undo.status_code == 404
    assert balances() == {"Kiran": 100.0}


def test_names_are_escaped_and_included_in_export(client, user_id):
    page = _add(client, "lent", "<b>Kiran</b>", "100").get_data(as_text=True)
    assert "<b>Kiran</b>" not in page
    export = client.get("/settings/export-data").get_json()
    assert export["lend_borrow"][0]["kind"] == "lent"


# --- Adding expenses by voice -----------------------------------------------------


@pytest.mark.parametrize(
    "sentence, amount, category, description",
    [
        ("I spent 200 on lunch", 200, "Food", "Lunch"),
        ("i spent ₹1,250.50 on groceries.", 1250.5, "Groceries", "Groceries"),
        ("I spent rs.300 for petrol", 300, "Transportation", "Petrol"),
        ("I have spent 200rs on lunch with friends", 200, "Food", "Lunch with friends"),
        ("Hey, can you add 150 for coffee?", 150, "Food", "Coffee"),
        ("add 200 food expense", 200, "Food", "Food"),
        ("Please add an expense of 90 for bus ticket", 90, "Transportation", "Bus ticket"),
        ("I paid 1,50,000 for house rent", 150000, "Rent", "House rent"),
        ("I paid the electricity bill 900", 900, "Bills and Taxes", "Electricity bill"),
        ("I bought shoes for 2000 rupees", 2000, "Clothing", "Shoes"),
        ("I bought 3 shirts for 1500", 1500, "Clothing", "3 shirts"),
        ("I spent 200 on 2 coffees", 200, "Food", "2 coffees"),
        ("I bought bread and butter for 50", 50, "Groceries", "Bread and butter"),
        ("I spent two hundred and fifty rupees on dinner", 250, "Food", "Dinner"),
        ("I spent five thousand on a trip", 5000, "Vacations", "Trip"),
        ("spent 2k on jeans", 2000, "Clothing", "Jeans"),
        ("I spent 1.5 lakh on furniture", 150000, "Household", "Furniture"),
        ("200 on snacks", 200, "Food", "Snacks"),
        ("lunch cost me 120", 120, "Food", "Lunch"),
        ("I gave 500 for donation", 500, "Miscellaneous", "Donation"),
        ("I paid 300 to the plumber", 300, "Household", "Plumber"),
        ("I spent a hundred on tea", 100, "Food", "Tea"),
    ],
)
def test_spoken_expense_is_added(say, expenses, sentence, amount, category, description):
    reply = say(sentence)
    assert reply["intent"] == "expense_added", reply["answer"]
    assert expenses() == [(amount, category, description, TODAY)]


@pytest.mark.parametrize(
    "sentence, when",
    [
        ("Yesterday I spent 200 on lunch", date(2025, 12, 16)),
        ("I spent 200 on lunch day before yesterday", date(2025, 12, 15)),
        ("I spent 200 on lunch on Monday", date(2025, 12, 15)),
        ("I spent 200 on lunch 3 days ago", date(2025, 12, 14)),
        ("I spent 200 on lunch on 5th December", date(2025, 12, 5)),
        ("on December 25 I spent 200 on lunch", date(2024, 12, 25)),
        ("I spent 200 on lunch on the 20th", date(2025, 11, 20)),
    ],
)
def test_spoken_dates(say, expenses, sentence, when):
    reply = say(sentence)
    assert reply["intent"] == "expense_added", reply["answer"]
    assert expenses() == [(200.0, "Food", "Lunch", when)]


def test_several_expenses_in_one_sentence(say, expenses):
    reply = say("Yesterday I spent 200 on food and 100 on bus, and 50 for tea")
    assert len(reply["data"]["created"]) == 3
    day = TODAY - timedelta(days=1)
    assert expenses() == [
        (50.0, "Food", "Tea", day),
        (100.0, "Transportation", "Bus", day),
        (200.0, "Food", "Food", day),
    ]


@pytest.mark.parametrize(
    "sentence",
    [
        "How much did I spend on food?",
        "how much did I spend on 2 coffees",
        "Did I spend 200 on lunch?",
        "Can I spend 500 on shoes?",
        "show what I spent this month",
        "my spending this month",
        "spent on food this month",
        "I spent on lunch",
        "I spent 200",
        "I spent 200 last week on food",
        "I didn't spend 200 on lunch",
        "I will spend 200 on lunch",
        "I want to spend 500 on shoes",
        "add 5000 to my savings goal",
        "add income 5000",
        "I bought 5 kg rice",
        "I spent 0 on lunch",
        "I spent 200 on food and lent Kiran 100",
        "I spent 99999999999999999999999999999999999 on lunch",
        "I lent 100",
        "I lent him 100",
        "I lent Kiran",
        "I lent Kiran 100 and Ravi 200",
        "I lent 100 to Kiran and 200 to Ravi",
        "Kiran owes me 200",
        "Kiran paid me back",
        "Kiran gave me 500",
        "who owes me money",
        "cancel netflix subscription",
        "hello",
        "200",
        "and and and",
    ],
)
def test_unclear_sentences_and_questions_save_nothing(say, expenses, balances, sentence):
    reply = say(sentence)
    assert reply["answer"]
    assert expenses() == [] and balances() == {}


# --- Lend & Borrow by voice ---------------------------------------------------------


@pytest.mark.parametrize(
    "sentences, expected",
    [
        (["I lent Kiran 100", "i lended kiran 100"], {"Kiran": 200.0}),
        (["I lend 100 to Kiran", "I lent my friend Kiran 100 rupees for lunch"], {"Kiran": 200.0}),
        (["I gave Kiran 100", "Kiran borrowed 50 from me"], {"Kiran": 150.0}),
        (["I borrowed 500 from Ravi yesterday"], {"Ravi": -500.0}),
        (["Ravi lent me five hundred"], {"Ravi": -500.0}),
        (["I lent Kiran Kumar 100"], {"Kiran Kumar": 100.0}),
        (["I lent Kiran 200", "Kiran paid me back"], {"Kiran": 0.0}),
        (["I lent Kiran 200", "Kiran returned 50"], {"Kiran": 150.0}),
        (["I lent Kiran 200", "Kiran paid me 50"], {"Kiran": 150.0}),
        (["I lent Kiran 200", "I got back 50 from Kiran"], {"Kiran": 150.0}),
        (["I lent Kiran 200", "I got my money back from Kiran"], {"Kiran": 0.0}),
        (["I lent Kiran 200", "Kiran gave me my money back"], {"Kiran": 0.0}),
        (["I lent Kiran 200", "cancel Kiran's debt"], {"Kiran": 0.0}),
        (["I borrowed 500 from Ravi", "I paid Ravi back"], {"Ravi": 0.0}),
        (["I borrowed 500 from Ravi", "I returned 200 to Ravi"], {"Ravi": -300.0}),
        (["I borrowed 500 from Ravi", "I paid back 200 to Ravi"], {"Ravi": -300.0}),
        (["I borrowed 500 from Ravi", "I paid Ravi 200"], {"Ravi": -300.0}),
        (["I lent Kiran 200", "Kiran returned 500"], {"Kiran": 200.0}),
        (["I lent Kiran 200", "I paid back Kiran"], {"Kiran": 200.0}),
        (["I lent Kiran 200", "How much does Kiran owe me?"], {"Kiran": 200.0}),
    ],
)
def test_spoken_lend_and_borrow(say, expenses, balances, sentences, expected):
    reply = say(*sentences)
    assert balances() == expected, reply["answer"]
    assert expenses() == []


def test_assistant_says_who_owes_what(say):
    say("I lent Kiran 100", "I lent Kiran 100", "I borrowed 500 from Ravi")
    assert say("Who owes me money?")["answer"] == "You owe Ravi ₹500.00.\nKiran owes you ₹200.00."
    assert say("How much does kiran owe me?")["answer"] == "Kiran owes you ₹200.00."


def test_undo_removes_only_what_was_added(client, user_id, expenses, balances):
    first = client.post("/assistant/api/ask", json={"question": "I spent 200 on lunch"}).get_json()
    second = client.post("/assistant/api/ask", json={"question": "I lent Kiran 100"}).get_json()
    assert client.post("/assistant/api/undo", json=first["data"]).status_code == 200
    assert expenses() == [] and balances() == {"Kiran": 100.0}
    assert client.post("/assistant/api/undo", json=second["data"]).status_code == 200
    assert balances() == {}
    assert client.post("/assistant/api/undo", json=second["data"]).status_code == 404


@pytest.mark.parametrize(
    "payload",
    [None, [], {}, {"created": []}, {"created": "x"}, {"created": [{"type": "user", "id": 1}]},
     {"created": [{"type": "debt", "id": "1"}]}, {"created": [{"type": "debt", "id": True}]}],
)
def test_undo_rejects_bad_requests(client, user_id, payload):
    assert client.post("/assistant/api/undo", json=payload).status_code == 400


def test_suggestions_never_save_anything(say, expenses, balances):
    for sentence in ("I lent 100", "I spent 200", "Who owes me money?", "hello"):
        for suggestion in say(sentence)["suggestions"]:
            say(suggestion)
    assert expenses() == [] and balances() == {}
