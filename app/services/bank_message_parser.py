"""Read payment details out of bank SMS text using plain rules (no AI, no network).

parse() returns None for anything that is not a completed payment, such as OTPs,
failed payments, payment requests, reminders, and offers.
"""

import re
from datetime import date
from decimal import Decimal

PAID = "paid"
RECEIVED = "received"
CASH = "Cash withdrawal"

MAX_AMOUNT = Decimal("9999999999.99")
MAX_PAYEE = 100

_NUM = r"(\d[\d,]*(?:\.\d{1,2})?)"
_CUR = r"(?:\brs\b\.?|\brs\.?(?=\d)|\binr\b|\binr(?=\d)|₹)"
_MONTHS = "jan feb mar apr may jun jul aug sep oct nov dec".split()

_WARNING = re.compile(
    r"\b(?:never|do not|don'?t|pls do not)\s+(?:share|disclose)\b[^.!\n]*", re.I
)
_NOT_A_PAYMENT = re.compile(
    r"\botp\b|one[ -]?time[ -]?pass|verification code|"
    r"\bfailed\b|\bdeclined\b|unsuccessful|could not be|not (?:been )?(?:processed|completed)|"
    r"has requested|requested money|requesting|collect request|payment request|"
    r"\b(?:will|shall|to|would) be (?:auto[- ]?)?(?:debited|credited|deducted|paid)|"
    r"\bis due\b|due (?:on|date|by)|\bupcoming\b|\bscheduled\b|"
    r"pre-?approved|apply now|\bget (?:up ?to|flat)|\bwin\b|\boffer\b",
    re.I,
)
_BANKISH = re.compile(
    r"\ba/?c\b|\bacct\b|\baccount\b|\bcard\b|\bupi\b|\bvpa\b|\bbank\b|\bwallet\b|\bimps\b|\bneft\b",
    re.I,
)
_DIRECTION = re.compile(
    r"\b(?P<out>debited|sent|paid|spent|withdrawn|transferred|purchase)\b"
    r"|\b(?P<in>credited|received|deposited|refunded|reversed)\b",
    re.I,
)
_AMOUNT_AFTER_VERB = re.compile(
    rf"\b(?:debited|credited)\s*(?:(?:by|for|with)\s*(?:{_CUR})?|{_CUR})\s*{_NUM}(?![\d/-])",
    re.I,
)
_AMOUNT = re.compile(rf"{_CUR}\s*:?\s*{_NUM}", re.I)
_BALANCE_BEFORE = re.compile(r"\b(?:bal|balance|limit|lmt|avl|avbl|available)\b[^\d]*$", re.I)

_DATES = [
    re.compile(r"\b(?P<y>\d{4})-(?P<m>\d{2})-(?P<d>\d{2})(?!\d)"),
    re.compile(
        rf"\b(?P<d>\d{{1,2}})[-/ ]?(?P<mon>{'|'.join(_MONTHS)})[a-z]*[-/ ,]*"
        r"(?P<y>\d{4}|\d{2})(?!\d)",
        re.I,
    ),
    re.compile(r"\b(?P<d>\d{1,2})[-/](?P<m>\d{1,2})[-/](?P<y>\d{4}|\d{2})(?!\d)"),
]
_REFERENCE = re.compile(
    r"\b(?:ref(?:erence)?\.?\s*(?:no|number|id)?|upi|rrn|utr|imps|txn(?:\s*id)?)\b"
    r"[\s.:#/-]*(?:P2[AM]/)?([A-Z]{0,6}\d{6,}[A-Z0-9]*)",
    re.I,
)

_VPA = r"[\w.\-]{2,}@[a-z][a-z0-9]+"
# Where a name stops: the date, the reference, a warning, or the end of the sentence
_END = (
    r"(?=\s*(?:\bon\b|\bref|\bupi\b|\bvia\b|\butr\b|\brrn\b|\bif not\b|\bnot (?:you|u)\b|"
    r"\bavl\b|\bbal\b|\bthru\b|[;,(\n]|\.(?:\s|$)|\.(?=UPI|Ref)|-\s*[A-Z]{2,}\b\s*$|$))"
)
_NAME = r"([^\n;,(]{2,80}?)"
_SLASH_PAYEE = re.compile(r"\bUPI/P2[AM]/\d+/([^/\n]+?)(?=\s+not (?:you|u)\b|/|\n|$)", re.I)
_CREDITED_PAYEE = re.compile(r";\s*([^;\n]{2,80}?)\s+credited\b", re.I)
_TO_VPA = re.compile(rf"\b(?:to|at|towards)\s+(?:vpa\s+)?({_VPA})", re.I)
_FROM_VPA = re.compile(rf"\b(?:from|by|vpa)\s+(?:vpa\s+)?({_VPA})", re.I)
_TO_NAME = re.compile(rf"\b(?:to|at|towards)\s+(?:vpa\s+)?{_NAME}{_END}", re.I)
_FROM_NAME = re.compile(rf"\bfrom\s+{_NAME}{_END}", re.I)
_BY_NAME = re.compile(rf"\bby\s+{_NAME}{_END}", re.I)
_NOT_A_NAME = re.compile(
    rf"^(?:{_CUR}|\d|your\b|you\b|a/?c\b|acct\b|account\b|upi\b|the\b|block\b)|"
    r"\b(?:a/?c|acct|account|card)\b",
    re.I,
)


def _find_amount(text):
    match = _AMOUNT_AFTER_VERB.search(text)
    raw = match.group(1) if match else None
    if raw is None:
        for found in _AMOUNT.finditer(text):
            if not _BALANCE_BEFORE.search(text[max(0, found.start() - 30):found.start()]):
                raw = found.group(1)
                break
    if raw is None:
        return None
    amount = Decimal(raw.replace(",", "")).quantize(Decimal("0.01"))
    return amount if 0 < amount <= MAX_AMOUNT else None


def _find_date(text):
    for pattern in _DATES:
        for match in pattern.finditer(text):
            parts = match.groupdict()
            month = (
                _MONTHS.index(parts["mon"].lower()) + 1 if parts.get("mon") else int(parts["m"])
            )
            year = int(parts["y"])
            try:
                return date(year + 2000 if year < 100 else year, month, int(parts["d"]))
            except ValueError:
                continue
    return None


def _find_payee(text, direction):
    if direction == PAID:
        if re.search(r"\bwithdrawn\b|\bATM\b", text, re.I):
            return CASH
        patterns = [_SLASH_PAYEE, _CREDITED_PAYEE, _TO_VPA, _TO_NAME]
    else:
        patterns = [_SLASH_PAYEE, _FROM_VPA, _FROM_NAME, _BY_NAME]
    for pattern in patterns:
        for match in pattern.finditer(text):
            name = " ".join(match.group(1).split()).strip(" .-:")
            if "@" in name or (len(name) >= 2 and not _NOT_A_NAME.search(name)):
                return name[:MAX_PAYEE]
    return None


def display_name(payee):
    """Readable name for a payee, hiding phone numbers used as UPI IDs."""
    if not payee:
        return "Unknown"
    name = payee.split("@")[0] if "@" in payee else payee
    digits = re.sub(r"\D", "", name)
    if len(digits) >= 8:
        return f"UPI ending {digits[-4:]}"
    name = " ".join(re.split(r"[\s._]+" if "@" in payee else r"\s+", name)).strip()
    if name in (name.upper(), name.lower()):
        name = " ".join(word[:1].upper() + word[1:].lower() for word in name.split())
    return name or "Unknown"


def parse(raw):
    """Return the payment in one bank message, or None if there is no completed payment."""
    text = str(raw or "").strip()
    checked = _WARNING.sub(" ", text)
    if _NOT_A_PAYMENT.search(checked) or not _BANKISH.search(checked):
        return None
    verb = _DIRECTION.search(checked)
    amount = _find_amount(checked)
    if not verb or amount is None:
        return None
    direction = PAID if verb.group("out") else RECEIVED
    reference = _REFERENCE.search(checked)
    return {
        "direction": direction,
        "amount": amount,
        "date": _find_date(checked),
        "payee": _find_payee(checked, direction),
        "reference": reference.group(1).upper() if reference else None,
    }
