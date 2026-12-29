"""Turns spoken or typed sentences into saved entries (no external APIs).

Examples: "I spent 200 on lunch", "I lent Kiran 100", "Kiran paid me back".

Nothing is saved unless the sentence clearly states an action and an amount.
Unclear sentences get a short question back. Every saved entry is reported in
``data["created"]`` so the page can offer Undo, since speech can be misheard.
"""

import re
from datetime import date, timedelta
from decimal import Decimal
from app.models import audit_model
from app.services import expense_service, lend_service

EXAMPLES = [
    "I spent 200 on lunch",
    "I lent Kiran 100",
    "I borrowed 500 from Ravi",
    "Kiran paid me back",
]

# Suggestions are sent on one tap, so they must be questions that save nothing.
SAFE_SUGGESTIONS = [
    "How much did I spend this month?",
    "Who owes me money?",
    "How much budget remains?",
]

# First match wins, so specific phrases come before general words.
CATEGORY_KEYWORDS = [
    ("Rent", "house rent|room rent|rent"),
    ("Bills and Taxes", (
        "bills and taxes|electricity|current bill|water bill|gas bill|phone bill|mobile bill|"
        "recharge|broadband|wifi|internet|insurance|emi|tax|taxes|fees?|netflix|spotify|"
        "subscription|utilities"
    )),
    ("Vacations", "vacations?|holiday|trip|tour|flights?|resort|hotel room|hotel stay|travel"),
    ("Food", (
        "food|lunch|dinner|breakfast|brunch|snacks?|tea|coffees?|chai|juice|restaurant|cafe|"
        "canteen|mess|pizzas?|burgers?|biryani|dosa|idli|noodles|sandwich|chocolates?|ice cream|"
        "cake|swiggy|zomato|hotel|eating|dining|meals?|drinks?"
    )),
    ("Groceries", (
        "grocery|groceries|supermarket|vegetables?|veggies|fruits?|milk|eggs?|rice|bread|"
        "chicken|meat|fish|oil|sugar|provisions|blinkit|zepto|bigbasket"
    )),
    ("Transportation", (
        "transportation|transport|petrol|diesel|fuel|bus|auto|rickshaw|taxi|cab|uber|ola|rapido|"
        "metro|train|parking|toll|bike|car|commute"
    )),
    ("Clothing", (
        "clothing|clothes|shirts?|t-?shirts?|pants?|jeans|dress|shoes?|sandals|slippers|jacket|"
        "saree|kurta|socks|apparel"
    )),
    ("Household", (
        "household|furniture|utensils|cleaning|detergent|soap|repairs?|plumber|electrician|maid|"
        "curtains?|bedsheets?|kitchen|home"
    )),
    ("Bills and Taxes", "bills?"),
]

_UNITS = {
    word: value
    for value, word in enumerate(
        "zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen "
        "fifteen sixteen seventeen eighteen nineteen".split()
    )
}
_UNITS.update(
    zip("twenty thirty forty fifty sixty seventy eighty ninety".split(), range(20, 100, 10))
)
_SCALES = {
    "hundred": 100, "thousand": 1000, "lakh": 100000, "lakhs": 100000,
    "million": 1000000, "crore": 10000000, "crores": 10000000,
}
_MONTHS = {
    name: number
    for number, names in enumerate(
        [
            ("january", "jan"), ("february", "feb"), ("march", "mar"), ("april", "apr"),
            ("may",), ("june", "jun"), ("july", "jul"), ("august", "aug"),
            ("september", "sept", "sep"), ("october", "oct"), ("november", "nov"),
            ("december", "dec"),
        ],
        start=1,
    )
    for name in names
}
_WEEKDAYS = ["monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"]

_MONTH_RE = "|".join(sorted(_MONTHS, key=len, reverse=True))
_CURRENCY = r"(?:rs|inr|rupees?|bucks|dollars?|euros?|pounds?)"
_NOT_MONEY = (
    r"kgs?|kms?|grams?|g|ml|litres?|liters?|l|am|pm|percent|days?|hours?|years?|months?|"
    r"dozen|pieces?|packets?"
)
_NUMBER_RE = re.compile(
    rf"(?:\b(?P<pre>{_CURRENCY})\s*)?(?<![\w.])(?P<num>\d+(?:\.\d+)?)(?![\w%])"
    rf"(?!\s*(?:{_NOT_MONEY})\b)(?:\s*(?P<post>{_CURRENCY})\b)?",
    re.I,
)
_LEAD_IN = re.compile(
    r"^(?:hey|hi|hello|ok|okay|so|um+|uh+|please|actually|and|then|also|today|"
    r"(?:can|could|will|would) you|(?:i want to|i need to|i'd like to|let me)"
    r"(?=\s+(?:add|record|log|note)\b))\b[\s,]*",
    re.I,
)
_QUESTION = re.compile(
    r"\bhow (?:much|many|is|are)\b|^(?:what|which|who|whom|when|where|why|how|did|do|does|is|are|"
    r"am|was|can|should|compare|show|list|tell)\b",
    re.I,
)
_ADD_VERB = r"(?:add|log|record|note(?: down)?|enter|put|save)"
_SPEND_VERB = r"(?:spent|spend|paid|pay|bought|buy|purchased|gave|given)"
_ADD_START = re.compile(rf"^(?:i\s+)?{_ADD_VERB}\b", re.I)
_SPEND_START = re.compile(rf"^(?:(?:i|we)\s+)?(?:have\s+|had\s+|just\s+)*{_SPEND_VERB}\b", re.I)
_LOAN_WORD = re.compile(r"\b(?:lent|lend|lended|loaned|borrow|borrowed)\b", re.I)
_NOT_DONE = re.compile(
    r"\b(?:didn'?t|did not|don'?t|do not|never|haven'?t|have not)\b"
    r"|\b(?:i|we)(?:'ll|\s+(?:will|shall|am going to|want to|plan to|should|might|may|would))\b"
    r"|\b(?:going to|gonna|planning to|tomorrow|next (?:week|month|year))\b",
    re.I,
)
_OTHER_FEATURE = re.compile(r"\b(?:goals?|budgets?|income|salary|recurring)\b", re.I)
_NOT_A_NAME = {
    "i", "me", "my", "we", "us", "he", "she", "him", "her", "they", "them", "it", "you",
    "someone", "somebody", "money", "back", "friend", "a friend", "my friend", "the", "to",
    "from", "cash", "some money",
}


class _NeedsMore(Exception):
    """The sentence is an entry, but something must be clarified first."""


# --- Reading numbers and dates ------------------------------------------------


def _words_to_digits(text):
    """Convert spoken numbers ('two hundred and fifty', '5 thousand', '2k')."""
    text = re.sub(
        r"(?<![\w.])(\d+(?:\.\d+)?)\s?k\b",
        lambda m: format((Decimal(m.group(1)) * 1000).normalize(), "f"),
        text,
        flags=re.I,
    )
    tokens = text.split()
    out = []
    i = 0
    while i < len(tokens):
        total, current, j, last = Decimal(0), None, i, None
        while j < len(tokens):
            word = tokens[j].lower().strip(",")
            if word == "a" and current is None and total == 0 and j + 1 < len(tokens) \
                    and tokens[j + 1].lower().strip(",") in _SCALES:
                current, last = Decimal(1), "unit"
            elif word in _UNITS and last in (None, "scale", "tens"):
                value = _UNITS[word]
                if last == "tens" and value >= 10:
                    break
                current = (current or 0) + value
                last = "tens" if value >= 20 else "unit"
            elif re.fullmatch(r"\d+(?:\.\d+)?", word) and last in (None, "scale"):
                current, last = (current or 0) + Decimal(word), "unit"
            elif word in _SCALES and (current is not None or total == 0):
                if last is None and j == i and word != "hundred" and word != "thousand":
                    break
                scale = _SCALES[word]
                if scale == 100:
                    current = (current or 1) * 100
                else:
                    total += (current or 1) * scale
                    current = None
                last = "scale"
            elif word == "and" and last == "scale" and j + 1 < len(tokens) \
                    and tokens[j + 1].lower().strip(",") in _UNITS:
                pass
            else:
                break
            j += 1
            if tokens[j - 1].endswith(","):
                break
        if last is None:
            out.append(tokens[i])
            i += 1
        else:
            comma = "," if tokens[j - 1].endswith(",") else ""
            out.append(format(total + (current or 0), "f") + comma)
            i = j
    return " ".join(out)


def _normalize(raw):
    text = str(raw or "").replace("\u2019", "'")
    text = re.sub(r"[₹$€£]", " rs ", text)
    text = re.sub(r"(?<=\d),(?=\d{2,3}(?!\d))", "", text)
    text = re.sub(r"\brs\.", "rs ", text, flags=re.I)
    text = re.sub(r"\brs(?=\d)", "rs ", text, flags=re.I)
    text = re.sub(rf"(?<=\d)(?={_CURRENCY}\b)", " ", text, flags=re.I)
    text = text.replace("/-", " ")
    text = re.sub(r"[.;!\n]+(?!\d)", ", ", text)
    text = re.sub(r"\s+", " ", text).strip(" ,")
    return re.sub(r"\s+,", ",", _words_to_digits(text))


def _safe_date(year, month, day):
    try:
        return date(year, month, day)
    except ValueError as exc:
        raise _NeedsMore("I couldn't understand the date. Please say it again.") from exc


def _take_date(text, today):
    """Return (entry_date, text without the date words)."""
    if re.search(r"\b(?:last|previous) (?:week|month|year)\b", text, re.I):
        raise _NeedsMore("Which day was that? You can say a date like \"on 5 December\".")

    def cut(match):
        return re.sub(r"\s+", " ", text[:match.start()] + " " + text[match.end():]).strip(" ,")

    for pattern, days in (
        (r"\b(?:the )?day before yesterday\b", 2), (r"\byesterday\b", 1), (r"\btoday\b", 0),
    ):
        match = re.search(pattern, text, re.I)
        if match:
            return today - timedelta(days=days), cut(match)

    match = re.search(r"\b(\d{1,3}) days? (?:ago|back)\b", text, re.I)
    if match:
        return today - timedelta(days=int(match.group(1))), cut(match)

    match = re.search(rf"\b(?:on|last|this) ({'|'.join(_WEEKDAYS)})\b", text, re.I)
    if match:
        back = (today.weekday() - _WEEKDAYS.index(match.group(1).lower())) % 7
        if back == 0 and match.group(0).lower().startswith("last"):
            back = 7
        return today - timedelta(days=back), cut(match)

    match = re.search(
        rf"\b(?:on )?(?:the )?(?P<d>\d{{1,2}})(?:st|nd|rd|th)?(?: of)? (?P<m>{_MONTH_RE})\b"
        rf"(?:,? (?P<y>20\d\d)\b)?"
        rf"|\b(?:on )?(?P<m2>{_MONTH_RE}) (?P<d2>\d{{1,2}})(?:st|nd|rd|th)?\b(?:,? (?P<y2>20\d\d)\b)?",
        text,
        re.I,
    )
    if match:
        month = _MONTHS[(match["m"] or match["m2"]).lower()]
        day, year = int(match["d"] or match["d2"]), match["y"] or match["y2"]
        when = _safe_date(int(year) if year else today.year, month, day)
        if when > today:
            if year:
                raise _NeedsMore("That date is in the future, so I haven't added it.")
            when = _safe_date(today.year - 1, month, day)
        return when, cut(match)

    match = re.search(r"\bon (?:the )?(\d{1,2})(?:st|nd|rd|th)\b", text, re.I)
    if match:
        day = int(match.group(1))
        when = _safe_date(today.year, today.month, day) if day <= today.day else None
        if when is None:
            last_month = today.replace(day=1) - timedelta(days=1)
            when = _safe_date(last_month.year, last_month.month, day)
        return when, cut(match)
    return today, text


def _take_leading_date(text, today):
    """Handle dates said first, as in 'Yesterday I spent 200 on lunch'."""
    try:
        when, rest = _take_date(text, today)
    except _NeedsMore:
        return today, text
    if rest and text.endswith(rest) and rest != text:
        return when, rest
    return today, text


def _find_amount(text):
    """Return the regex match for the money amount, or None if there is none."""
    found = [
        m for m in _NUMBER_RE.finditer(text)
        if not re.search(r"\bin $", text[:m.start()], re.I) or m["pre"] or m["post"]
    ]
    if len(found) > 1:
        tests = [
            lambda m: m["pre"] or m["post"],
            lambda m: re.search(
                r"\b(?:spent|spend|paid|pay|gave|given|lent|lend|lended|loaned|borrowed|returned|repaid|got|"
                r"received|back) $", text[:m.start()], re.I),
            lambda m: re.match(r"\s*(?:on|for|to|from)\b", text[m.end():], re.I),
            lambda m: re.search(r"\b(?:for|of|worth|at) $", text[:m.start()], re.I),
        ]
        for test in tests:
            chosen = [m for m in found if test(m)]
            if chosen:
                found = chosen
                break
    if not found:
        return None
    if len(found) > 1:
        raise _NeedsMore("I heard more than one amount. Please tell me one entry at a time.")
    amount = Decimal(found[0]["num"])
    if amount < Decimal("0.01") or amount > lend_service.MAX_AMOUNT:
        raise _NeedsMore("That amount doesn't look right. Please say it again.")
    return found[0]


# --- Expenses -----------------------------------------------------------------


def guess_category(text):
    """Pick the best of the nine categories for a description."""
    for category, words in CATEGORY_KEYWORDS:
        if re.search(rf"\b(?:{words})\b", text, re.I):
            return category
    return "Miscellaneous"


def _split_expenses(text):
    """Split 'food for 200 and 100 on bus', keeping 'bread and butter' together."""
    parts = re.split(r"\s*(?:,|\band\b|\bthen\b|\bplus\b)\s*", text, flags=re.I)
    seps = re.findall(r"\s*(?:,|\band\b|\bthen\b|\bplus\b)\s*", text, flags=re.I)
    starts_new = re.compile(
        rf"^(?:{_NUMBER_RE.pattern})\s*(?:on|for)\b|\b{_CURRENCY}\b|\bfor \d+(?:\.\d+)?$"
        rf"|^(?:(?:i|we)\s+)?(?:{_SPEND_VERB}|{_ADD_VERB})\b.*\d|^[^\d]+ \d+(?:\.\d+)?$",
        re.I,
    )
    groups = [parts[0]]
    for sep, part in zip(seps, parts[1:]):
        if starts_new.search(part) and _NUMBER_RE.search(groups[-1]):
            groups.append(part)
        else:
            groups[-1] += sep + part
    return [g.strip(" ,") for g in groups if g.strip(" ,")]


def _describe(text, match):
    before = re.sub(r"\b(?:for|of|worth|at|cost|costing)\s*$", "", text[:match.start()], flags=re.I)
    rest = f"{before} {text[match.end():]}"
    rest = _SPEND_START.sub(" ", rest.strip())
    rest = _ADD_START.sub(" ", rest.strip())
    rest = re.sub(r"\b(?:to|in|into) (?:my )?expenses?\b", " ", rest, flags=re.I)
    rest = re.sub(r"^\s*(?:an?\s+)?expenses?\b|\bexpenses?\s*$", " ", rest, flags=re.I)
    filler = re.compile(r"^(?:on|for|in|at|to|of|as|the|a|an|my|some|this|that|it)\b[\s,]*", re.I)
    rest = re.sub(r"\s+", " ", rest).strip(" ,-?")
    while filler.match(rest):
        rest = filler.sub("", rest, count=1)
    rest = re.sub(r"\s+(?:on|for|in|at|to|of)$", "", rest, flags=re.I).strip(" ,-?")
    return (rest[:1].upper() + rest[1:])[:200]


def _parse_expenses(text, today):
    """Return expense dicts, or None when the text is not an expense command."""
    cost = re.match(rf"^(.+?) costs? (?:me )?({_NUMBER_RE.pattern})(.*)$", text, re.I)
    if cost and not re.match(r"^(?:it|that|this)$", cost.group(1), re.I):
        text = f"spent {cost.group(2)} on {cost.group(1)} {cost.groups()[-1]}".strip()
    # A bare "200 on food" also counts as a command.
    bare = re.match(rf"^(?:{_NUMBER_RE.pattern})\s+(?:on|for)\s+\w", text, re.I)
    adding = bool(_ADD_START.match(text))
    if not (adding or bare or _SPEND_START.match(text)):
        return None
    if _LOAN_WORD.search(text):
        raise _NeedsMore("Please tell me one entry at a time, like \"I lent Kiran 100\".")
    if adding and _OTHER_FEATURE.search(text):
        raise _NeedsMore(
            "I can add expenses and lend or borrow entries. Please use the menu to add that."
        )

    expenses = []
    for part in _split_expenses(text):
        when, part = _take_date(part, today)
        match = _find_amount(part)
        if not match:
            raise _NeedsMore('How much was it? Say it like "I spent 200 on lunch".')
        description = _describe(part, match)
        if not description:
            raise _NeedsMore(
                f'What was the {match["num"]} for? Say it like "I spent {match["num"]} on lunch".'
            )
        expenses.append(
            {
                "amount": Decimal(match["num"]).quantize(Decimal("0.01")),
                "description": description,
                "category": guess_category(description),
                "date": when,
            }
        )
    # "Yesterday I spent 200 on food and 100 on bus" applies the date to both.
    dated = [e["date"] for e in expenses if e["date"] != today]
    if len(expenses) > 1 and dated and expenses[0]["date"] != today:
        for expense in expenses:
            if expense["date"] == today:
                expense["date"] = expenses[0]["date"]
    return expenses


# --- Lend & Borrow --------------------------------------------------------------

_P = r"(?P<person>[^\d,]+?)"
_NOTE = r"(?:\s+(?:for|as)\s+(?P<note>.+))?"
_I = r"(?:(?:i|we)\s+)?(?:have\s+|had\s+|just\s+)*"
_LENT_VERB = r"(?:lent|lend|lended|loaned|loan)"
_IT = r"(?:it|(?:my |the |your )?(?:money|cash|amount|loan)|everything|all|full(?: amount)?)"

# AMT stands for the amount, which is replaced before matching.
_LOAN_PATTERNS = [
    ("settle", rf"{_I}(?:got|get|received|collected)(?: back)? AMT(?: back)? from {_P}"),
    ("settle", rf"{_I}(?:got|get|received|collected)(?: {_IT})?(?: back)? from {_P}(?: AMT)?"),
    ("settle", rf"(?!(?:i|we)\s){_P} (?:has |have )?(?:paid|pay|gave|given|returned|sent)"
               rf"(?: me)?(?: back)? (?:AMT|{_IT})(?: back)?(?: to me)?"),
    ("settle", rf"(?!(?:i|we)\s){_P} (?:has |have )?(?:paid|returned|repaid|settled)"
               rf"(?: me)?(?: back)?(?: {_IT})?"),
    ("settle", rf"{_I}(?:paid|gave|given|returned|repaid)(?: back)? AMT(?: back)? to {_P}(?: back)?"),
    ("settle", rf"{_I}(?:paid|gave|repaid|returned|settled)(?: back)?(?: {_IT})?(?: to| with)? {_P}"
               rf"(?: back)?(?: AMT)?(?: back)?"),
    ("settle", rf"(?:cancel|clear|settle|close)(?: up)?(?: with)? {_P}(?:'s)?"
               rf"(?: (?:debt|loan|money|amount|balance))?"),
    ("lent", rf"{_I}(?:{_LENT_VERB}|gave|given) AMT to {_P}{_NOTE}"),
    ("lent", rf"{_I}(?:{_LENT_VERB}|gave|given)(?: to)? {_P} AMT{_NOTE}"),
    ("lent", rf"(?!(?:i|we)\s){_P} (?:has )?(?:borrowed|took) AMT(?: from me)?{_NOTE}"),
    ("lent", rf"(?!(?:i|we)\s){_P} (?:has )?borrowed from me AMT{_NOTE}"),
    ("borrowed", rf"{_I}(?:borrowed|borrow|took) AMT from {_P}{_NOTE}"),
    ("borrowed", rf"{_I}(?:borrowed|borrow)(?: from)? {_P} AMT{_NOTE}"),
    ("borrowed", rf"(?!(?:i|we)\s){_P} (?:has )?{_LENT_VERB} me AMT{_NOTE}"),
    ("borrowed", rf"(?!(?:i|we)\s){_P} (?:has )?{_LENT_VERB} AMT to me{_NOTE}"),
]


def _clean_person(name):
    name = re.sub(
        r"^my (?:friend|brother|sister|cousin|roommate|colleague)\s+(?=\w)", "", name.strip(), flags=re.I
    )
    name = re.sub(r"^my\s+", "", name, flags=re.I).strip(" ,'?")
    return lend_service.clean_name(name)


def _parse_loan(text, today, user_id):
    """Return a lend/borrow/settle dict, or None when it is not about a loan."""
    explicit = bool(re.match(rf"^{_I}(?:{_LENT_VERB}|borrowed|borrow)\b", text, re.I))
    if not explicit and not re.search(
        r"\b(?:lent|lend|lended|loaned|borrowed|took|gave|given|paid|pay|repaid|returned|sent|"
        r"settled?|cancel|clear|close|got|get|received|collected)\b", text, re.I
    ):
        return None

    when, body = _take_date(text, today)
    try:
        match = _find_amount(body)
    except _NeedsMore:
        if explicit:
            raise
        return None
    amount = None
    if match:
        amount = Decimal(match["num"]).quantize(Decimal("0.01"))
        body = f"{body[:match.start()]} AMT {body[match.end():]}"
    body = re.sub(r"\s+", " ", body).strip(" ,?")

    for action, pattern in _LOAN_PATTERNS:
        found = re.fullmatch(pattern, body, re.I)
        if not found:
            continue
        raw_person = found["person"].strip()
        if "AMT" in raw_person:
            continue
        person = _clean_person(raw_person)
        entry = {
            "action": action,
            "person": person,
            "amount": amount,
            "date": when,
            "note": found.groupdict().get("note"),
        }
        if action != "settle":
            if person.casefold() in _NOT_A_NAME or not person:
                raise _NeedsMore('Who was it? Say the name, like "I lent Kiran 100".')
            if re.search(r"\band\b", person, re.I) or len(person) > lend_service.MAX_NAME:
                raise _NeedsMore("Please tell me about one person at a time.")
            return entry

        known = lend_service.find_person(user_id, person)
        if known and known["balance"] != 0:
            they_pay = not re.match(rf"^{_I}(?:paid|gave|given|returned|repaid|settled)\b", body, re.I)
            neutral = re.match(r"^(?:cancel|clear|settle|close|i settled|we settled)\b", body, re.I)
            if neutral or they_pay == (known["balance"] > 0):
                return entry
            if "back" not in body.lower() and not re.search(r"\b(?:returned|repaid)\b", body, re.I):
                continue
            who = (
                f"{known['name']} owes you" if known["balance"] > 0
                else f"you owe {known['name']}"
            )
            raise _NeedsMore(f"That doesn't match my records, because {who}. Nothing was changed.")
        came_from_them = re.match(rf"^{_I}(?:got|get|received|collected)\b", body, re.I)
        says_back = re.search(r"\b(?:back|returned|repaid)\b", body, re.I)
        to_me = re.search(r"\b(?:paid|gave|given|sent) me\b", body, re.I)
        if person.casefold() in _NOT_A_NAME and (says_back or to_me):
            raise _NeedsMore('Who was it? Say the name, like "Kiran paid me back".')
        if says_back or to_me or came_from_them:
            raise _NeedsMore(
                f"There is nothing pending with {person}, so I changed nothing. "
                f'If you borrowed money, say "I borrowed 100 from {person}".'
            )

    if explicit:
        if amount is None:
            raise _NeedsMore('How much was it? Say it like "I lent Kiran 100".')
        raise _NeedsMore('Who was it, and how much? Say it like "I lent Kiran 100".')
    return None


# --- Saving and replying ----------------------------------------------------------


def _reply(answer, intent, created=None):
    return {
        "answer": answer,
        "intent": intent,
        "data": {"created": created or []},
        "suggestions": SAFE_SUGGESTIONS,
    }


def _day(when, today):
    if when == today:
        return "today"
    if when == today - timedelta(days=1):
        return "yesterday"
    return f"{when.day} {when.strftime('%B %Y')}"


def balance_text(person, money):
    """Plain sentence for one person's balance."""
    if person["balance"] > 0:
        return f"{person['name']} owes you {money(person['balance'])}."
    if person["balance"] < 0:
        return f"You owe {person['name']} {money(-person['balance'])}."
    return f"You and {person['name']} are all settled."


def _save_loan(user_id, entry, today, money):
    if entry["action"] == "settle":
        result = lend_service.settle(user_id, entry["person"], entry["amount"], entry["date"])
        entry_id, kind, name, amount = (
            result["id"], result["kind"], result["name"], result["amount"]
        )
        done = (
            f"Got back {money(amount)} from {name}"
            if kind == lend_service.GOT_BACK
            else f"Paid back {money(amount)} to {name}"
        )
    else:
        if entry["amount"] is None:
            raise _NeedsMore('How much was it? Say it like "I lent Kiran 100".')
        kind, name, amount = entry["action"], entry["person"], entry["amount"]
        entry_id = lend_service.add_entry(
            user_id, name, kind, amount, entry["note"], entry["date"]
        )
        done = (
            f"You lent {name} {money(amount)}"
            if kind == lend_service.LENT
            else f"You borrowed {money(amount)} from {name}"
        )
    audit_model.log_event(user_id, f"debt.{kind}", f"Assistant: {name}: {amount:,.2f}")
    person = lend_service.find_person(user_id, name)
    return _reply(
        f"Done. {done} ({_day(entry['date'], today)}). {balance_text(person, money)}",
        "lend_borrow_added",
        [{"type": "debt", "id": entry_id}],
    )


def _save_expenses(user_id, expenses, today, money):
    created, lines = [], []
    for item in expenses:
        expense_id = expense_service.add_expense(
            user_id, item["amount"], item["category"], item["description"], item["date"]
        )
        created.append({"type": "expense", "id": expense_id})
        lines.append(
            f"{money(item['amount'])} for {item['description']} "
            f"in {item['category']} ({_day(item['date'], today)})"
        )
    audit_model.log_event(
        user_id, "assistant.expense_added", f"Added {len(created)} expense(s) through the assistant"
    )
    answer = f"Added {lines[0]}." if len(lines) == 1 else "Added:\n• " + "\n• ".join(lines)
    return _reply(answer, "expense_added", created)


def handle(user_id, raw_text, today, money):
    """Save the entry described by the text. Returns None if it is not an entry."""
    text = _normalize(raw_text)
    while _LEAD_IN.match(text):
        text = _LEAD_IN.sub("", text, count=1)
    text = re.sub(r"[\s,]*\bplease$", "", text, flags=re.I)
    if not text or _QUESTION.search(text):
        return None
    if text.endswith("?") and not _ADD_START.match(text):
        return None

    try:
        day, text = _take_leading_date(text, today)
        if _NOT_DONE.search(text):
            if (_SPEND_START.match(text) or _LOAN_WORD.search(text) or re.search(r"\d", text)):
                return _reply(
                    "I haven't added anything. Tell me once the money is actually spent.",
                    "not_added",
                )
            return None

        loan = _parse_loan(text, day, user_id)
        if loan:
            return _save_loan(user_id, loan, today, money)
        expenses = _parse_expenses(text, day)
        if expenses:
            return _save_expenses(user_id, expenses, today, money)
    except _NeedsMore as exc:
        return _reply(str(exc), "needs_details")
    except ValueError as exc:
        return _reply(str(exc), "not_added")
    return None


def undo(user_id, items):
    """Remove entries the assistant just added. Returns how many were removed."""
    removed = 0
    for item in items:
        if item["type"] == "expense":
            removed += bool(expense_service.delete_user_expense(item["id"], user_id))
        else:
            removed += bool(lend_service.remove_entry(user_id, item["id"]))
    if removed:
        audit_model.log_event(user_id, "assistant.undo", f"Undid {removed} assistant entry(ies)")
    return removed
