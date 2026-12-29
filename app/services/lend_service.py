"""Lend & Borrow rules: same-name totals, repayments, and safe removal.

Balance per person = lent - got_back - borrowed + paid_back
  positive -> they owe the user, negative -> the user owes them.
"""

from datetime import date
from decimal import Decimal
from app.models import debt_model

LENT = "lent"
BORROWED = "borrowed"
GOT_BACK = "got_back"
PAID_BACK = "paid_back"

KIND_LABELS = {
    LENT: "You lent",
    BORROWED: "You borrowed",
    GOT_BACK: "Got back",
    PAID_BACK: "You paid back",
}
_SIGN = {LENT: 1, GOT_BACK: -1, BORROWED: -1, PAID_BACK: 1}

MAX_AMOUNT = Decimal("9999999999.99")
MAX_NAME = 60
MAX_NOTE = 150
ZERO = Decimal("0.00")


def _money(value):
    return Decimal(str(value or 0)).quantize(Decimal("0.01"))


def clean_name(name):
    """Tidy spacing, and capitalize names typed entirely in lowercase."""
    cleaned = " ".join(str(name or "").split())
    if cleaned == cleaned.lower():
        cleaned = " ".join(part[:1].upper() + part[1:] for part in cleaned.split())
    return cleaned


def person_key(name):
    """Key that treats 'Kiran', 'kiran ' and 'KIRAN' as the same person."""
    return " ".join(str(name or "").split()).casefold()


def get_people(user_id):
    """Return one summary per person, with same-name entries added together."""
    people = {}
    for row in debt_model.list_entries(user_id):
        key = person_key(row["person_name"])
        person = people.setdefault(
            key,
            {
                "key": key,
                "name": row["person_name"],
                "balance": ZERO,
                "lent_left": ZERO,
                "borrowed_left": ZERO,
                "entries": [],
            },
        )
        entry = dict(row)
        entry["amount"] = _money(row["amount"])
        entry["label"] = KIND_LABELS[row["kind"]]
        person["entries"].append(entry)
        person["balance"] += _SIGN[row["kind"]] * entry["amount"]
        if row["kind"] == LENT:
            person["lent_left"] += entry["amount"]
        elif row["kind"] == GOT_BACK:
            person["lent_left"] -= entry["amount"]
        elif row["kind"] == BORROWED:
            person["borrowed_left"] += entry["amount"]
        else:
            person["borrowed_left"] -= entry["amount"]

    result = list(people.values())
    for person in result:
        person["entries"].reverse()
    result.sort(key=lambda p: (-abs(p["balance"]), p["key"]))
    return result


def find_person(user_id, name):
    """Return the summary for a name, or None if there are no entries."""
    key = person_key(name)
    return next((p for p in get_people(user_id) if p["key"] == key), None)


def get_totals(people):
    """Return how much the user should receive and has to give back."""
    to_get = sum((p["balance"] for p in people if p["balance"] > 0), ZERO)
    to_give = sum((-p["balance"] for p in people if p["balance"] < 0), ZERO)
    return {"to_get": to_get, "to_give": to_give, "net": to_get - to_give}


def add_entry(user_id, person_name, kind, amount, note=None, entry_date=None):
    """Record money lent or borrowed and return the new entry id."""
    if kind not in (LENT, BORROWED):
        raise ValueError("Please choose either lent or borrowed.")
    name = clean_name(person_name)
    if not name:
        raise ValueError("Please enter the person's name.")
    if len(name) > MAX_NAME:
        raise ValueError(f"Name must be {MAX_NAME} characters or fewer.")
    clean_amount = _money(amount)
    if clean_amount <= 0 or clean_amount > MAX_AMOUNT:
        raise ValueError("Please enter a valid amount greater than zero.")

    existing = find_person(user_id, name)
    if existing:
        name = existing["name"]
    clean_note = " ".join(str(note or "").split())[:MAX_NOTE] or None
    return debt_model.create_entry(
        user_id, name, kind, clean_amount, clean_note, entry_date or date.today()
    )


def settle(user_id, person_name, amount=None, entry_date=None):
    """Record money returned. Without an amount, the whole balance is cleared."""
    person = find_person(user_id, person_name)
    if not person or person["balance"] == 0:
        raise ValueError(
            f"There is nothing left to settle with {clean_name(person_name)}."
        )
    outstanding = abs(person["balance"])
    clean_amount = outstanding if amount is None else _money(amount)
    if clean_amount <= 0:
        raise ValueError("Please enter an amount greater than zero.")
    if clean_amount > outstanding:
        raise ValueError(
            f"That is more than the {outstanding:,.2f} left with {person['name']}."
        )
    kind = GOT_BACK if person["balance"] > 0 else PAID_BACK
    entry_id = debt_model.create_entry(
        user_id, person["name"], kind, clean_amount, None, entry_date or date.today()
    )
    return {
        "id": entry_id,
        "name": person["name"],
        "kind": kind,
        "amount": clean_amount,
        "remaining": outstanding - clean_amount,
    }


def remove_entry(user_id, entry_id):
    """Delete an entry added by mistake. Returns the entry, or None if not found."""
    entry = debt_model.get_entry(entry_id, user_id)
    if not entry:
        return None
    person = find_person(user_id, entry["person_name"])
    amount = _money(entry["amount"])
    left = {LENT: person["lent_left"], BORROWED: person["borrowed_left"]}.get(entry["kind"])
    if left is not None and left < amount:
        raise ValueError(
            "This amount was already paid back. Remove the payback entry first."
        )
    debt_model.delete_entry(entry_id, user_id)
    return entry
