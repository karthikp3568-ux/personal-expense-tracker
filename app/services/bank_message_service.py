"""Turn bank messages into expenses, asking the user whenever it is not sure.

The message text and account number are never stored. References and payee keys
are kept only as keyed hashes, used to spot repeats and remember choices.
"""

import hashlib
import hmac
import logging
import re
import secrets
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from flask import current_app
from pymysql.err import IntegrityError
from app.constants import CATEGORIES, INCOME_SOURCES
from app.models import bank_message_model as model
from app.models import income_model, notification_model, transaction_model
from app.services import lend_service
from app.services.bank_message_parser import CASH, PAID, display_name, parse
from app.services.voice_entry_service import guess_category

logger = logging.getLogger(__name__)

SKIP = "skip"
LEND = "lend"
MAX_MESSAGE = 1000
MAX_PASTED = 50
OLDEST_DAYS = 366
_INDIA = timezone(timedelta(hours=5, minutes=30))

# Shop and app names that say what the payment was for
_MERCHANTS = [
    ("Food", "swiggy|zomato|domino|mcdonald|\\bkfc\\b|starbucks|eatclub|eatsure|faasos"),
    ("Groceries", "blinkit|zepto|bigbasket|\\bd ?mart\\b|avenue supermart|jiomart|more retail"),
    ("Transportation", (
        "\\buber\\b|\\bola\\b|olacabs|rapido|namma ?yatri|\\bbmtc\\b|\\bksrtc\\b|\\bmetro rail|"
        "\\bbmrcl?\\b|indian ?oil|bharat petrol|hindustan petrol|\\bhpcl\\b|\\bbpcl\\b|fastag"
    )),
    ("Clothing", "myntra|\\bajio\\b|\\bzudio\\b|westside|lifestyle"),
    ("Bills and Taxes", (
        "airtel|\\bjio\\b|vodafone|\\bbsnl\\b|\\bbescom\\b|\\bact fibernet|netflix|spotify|hotstar"
    )),
    ("Vacations", "irctc|redbus|makemytrip|goibibo|cleartrip|\\bindigo\\b|\\boyo\\b|airbnb"),
]


def today_in_india():
    """Bank messages use Indian time, while the server may run in another time zone."""
    return datetime.now(_INDIA).date()


def _keyed_hash(user_id, *parts):
    message = "\x1f".join(str(part) for part in (user_id, *parts))
    key = current_app.config["SECRET_KEY"].encode()
    return hmac.new(key, message.encode(), hashlib.sha256).hexdigest()


def _payee_key(user_id, direction, payee):
    if not payee or payee == CASH:
        return None
    return _keyed_hash(user_id, "payee", direction, " ".join(payee.split()).casefold())


def suggest_category(payee):
    """Category for a well-known shop name, or None when it is only a person or unknown."""
    if not payee or payee == CASH:
        return None
    for category, words in _MERCHANTS:
        if re.search(words, payee, re.I):
            return category
    guess = guess_category(display_name(payee))
    return None if guess == "Miscellaneous" else guess


def _decide(user_id, payment):
    """Return (status, reason, suggestion) for a freshly read payment."""
    learned = model.get_rule(user_id, payment["payee_key"]) if payment["payee_key"] else None
    if payment["direction"] != PAID:
        return "pending", "Money received. Is it income, or someone paying you back?", learned
    suggestion = learned or suggest_category(payment["raw_payee"])
    if payment["raw_payee"] == CASH:
        return "pending", "Cash withdrawal. Count it only if you won't add the cash spends.", None
    if payment["unsure_date"]:
        return "pending", "The date in the message was missing or looked wrong.", suggestion
    if learned == SKIP:
        return "skipped", None, SKIP
    if learned == LEND or suggestion is None:
        return "pending", "What was this payment for?", suggestion
    if model.find_manual_expense(user_id, payment["amount"], payment["entry_date"]):
        return "pending", "You already added an expense of this amount on that day.", suggestion
    return "saved", None, suggestion


def _notify(user_id, payment_id, payment):
    """Show waiting payments on the bell. Never blocks saving the payment itself."""
    try:
        notification_model.create_notification(
            user_id, "bank", "Please check a payment",
            f"{payment['amount']:,.2f} {payment['direction']}: {payment['payee']}",
            severity="info", dedup_key=f"bank:{payment_id}",
        )
    except Exception:
        logger.exception("Could not add the bank payment notification")


def _clear_notification(user_id, payment_id):
    try:
        notification_model.mark_read_by_key(user_id, f"bank:{payment_id}")
    except Exception:
        logger.exception("Could not clear the bank payment notification")


def receive(user_id, text, notify=False):
    """Handle one message. Returns saved, pending, skipped, repeat, or ignored."""
    text = str(text or "").strip()
    parsed = parse(text) if len(text) <= MAX_MESSAGE else None
    if not parsed:
        return "ignored"

    today = today_in_india()
    found = parsed["date"]
    good_date = found is not None and today - timedelta(days=OLDEST_DAYS) <= found <= today
    # Without a reference number, only the exact same text counts as a repeat
    reference = parsed["reference"] or " ".join(text.split()).casefold()
    payment = {
        "ref_hash": _keyed_hash(user_id, "ref", parsed["direction"], reference),
        "direction": parsed["direction"],
        "amount": parsed["amount"],
        "raw_payee": parsed["payee"],
        "payee": display_name(parsed["payee"])[:100],
        "payee_key": _payee_key(user_id, parsed["direction"], parsed["payee"]),
        "entry_date": found if good_date else today,
        "unsure_date": not good_date,
    }
    if model.payment_exists(user_id, payment["ref_hash"]):
        return "repeat"

    status, reason, suggestion = _decide(user_id, payment)
    payment.update(status=status, reason=reason, suggestion=suggestion)
    try:
        # The payment and its expense are committed together
        payment_id = model.create_payment(user_id, payment, commit=status != "saved")
        if status == "saved":
            transaction_id = transaction_model.create_transaction(
                user_id, payment["amount"], suggestion, payment["payee"],
                payment["entry_date"], commit=False,
            )
            model.set_transaction(payment_id, user_id, transaction_id)
    except IntegrityError:
        if model.payment_exists(user_id, payment["ref_hash"]):
            return "repeat"  # the same message arrived twice at the same moment
        raise
    if status == "pending" and notify:
        _notify(user_id, payment_id, payment)
    return status


def receive_many(user_id, text):
    """Handle pasted messages separated by blank lines. Returns a count per result."""
    counts = {}
    messages = [part for part in re.split(r"\n\s*\n", str(text or "").replace("\r", "")) if part.strip()]
    if len(messages) > MAX_PASTED:
        raise ValueError(f"Please paste up to {MAX_PASTED} messages at a time.")
    for message in messages:
        result = receive(user_id, message)
        counts[result] = counts.get(result, 0) + 1
    return counts


def choices_for(direction):
    """(value, label) options for a waiting payment."""
    if direction == PAID:
        main = [(category, category) for category in CATEGORIES]
        lend = "Lent, or paid someone back"
    else:
        main = [(source, f"Income: {source}") for source in INCOME_SOURCES]
        lend = "Borrowed, or someone paid me back"
    return main + [(LEND, lend), (SKIP, "Don't count this")]


def _save_lend(user_id, name, payment):
    """Clear what is owed first; anything beyond that is new lending or borrowing."""
    amount = Decimal(str(payment["amount"])).quantize(Decimal("0.01"))
    person = lend_service.find_person(user_id, name)
    balance = person["balance"] if person else Decimal("0")
    paid = payment["direction"] == PAID
    owed = max(Decimal("0"), -balance if paid else balance)
    returned = min(owed, amount)
    if returned:
        lend_service.settle(user_id, name, returned, payment["entry_date"])
    if amount > returned:
        kind = lend_service.LENT if paid else lend_service.BORROWED
        lend_service.add_entry(
            user_id, name, kind, amount - returned, "From bank message", payment["entry_date"]
        )


def resolve(user_id, payment_id, choice, name, remember=False):
    """Save a waiting payment the way the user chose. Returns None if it is not theirs."""
    payment = model.get_payment(payment_id, user_id)
    if not payment:
        return None
    if choice not in dict(choices_for(payment["direction"])):
        raise ValueError("Please choose what this payment was.")
    clean = " ".join(str(name or "").split()) or payment["payee"]
    limit = lend_service.MAX_NAME if choice == LEND else 100
    if len(clean) > limit:
        raise ValueError(f"Name must be {limit} characters or fewer.")

    try:
        if not model.claim_pending(payment_id, user_id, "skipped" if choice == SKIP else "saved"):
            raise ValueError("That payment was already handled.")
        if choice == LEND:
            _save_lend(user_id, clean, payment)
        elif choice != SKIP and payment["direction"] == PAID:
            transaction_id = transaction_model.create_transaction(
                user_id, payment["amount"], choice, clean, payment["entry_date"], commit=False
            )
            model.set_transaction(payment_id, user_id, transaction_id)
        elif choice != SKIP:
            income_model.create_income(
                user_id, payment["amount"], choice, clean, payment["entry_date"]
            )
        else:
            model.set_transaction(payment_id, user_id, None)
    except Exception:
        model.rollback()
        raise

    if remember and payment["payee_key"]:
        model.save_rule(user_id, payment["payee_key"], choice)
    _clear_notification(user_id, payment_id)
    return payment


def forget(user_id, payment_id):
    """Stop doing the same thing automatically for this payee."""
    payment = model.get_payment(payment_id, user_id)
    if not payment or not payment["payee_key"]:
        return None
    model.delete_rule(user_id, payment["payee_key"])
    return payment


def learn_from_edit(user_id, transaction_id, category):
    """When the user corrects a category, use it for that payee from now on."""
    try:
        payee_key = model.get_payee_key_for_transaction(transaction_id, user_id)
        if payee_key:
            model.save_rule(user_id, payee_key, category)
    except Exception:
        logger.exception("Could not remember the corrected category")


def _token_hash(token):
    return hashlib.sha256(token.encode()).hexdigest()


def create_link_token(user_id):
    """Create the phone's secret. Only its hash is stored, so it is shown just once."""
    token = secrets.token_urlsafe(32)
    model.replace_link(user_id, _token_hash(token))
    return token


def link_owner(token):
    return model.get_link_owner(_token_hash(token))
