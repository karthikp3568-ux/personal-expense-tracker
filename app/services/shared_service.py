"""Business logic for shared expense splitting and debt simplification."""

from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from app.models import shared_model

CENT = Decimal("0.01")


def _parse_money(value, label="Amount"):
    """Parse a value into a finite Decimal quantized to two decimal places."""
    if value is None or str(value).strip() == "":
        raise ValueError(f"{label} is required.")
    try:
        dec = Decimal(str(value).strip())
    except (InvalidOperation, ValueError, TypeError) as exc:
        raise ValueError(f"{label} must be a valid number.") from exc
    if not dec.is_finite():
        raise ValueError(f"{label} must be a finite number.")
    return dec.quantize(CENT, rounding=ROUND_HALF_UP)


def compute_equal_splits(amount, member_ids):
    """Return penny-balanced list[(member_id, Decimal)] summing exactly to amount."""
    total = _parse_money(amount, "Amount")
    if total <= 0:
        raise ValueError("Expense amount must be greater than zero.")

    # Preserve order while deduplicating member IDs
    unique_ids = []
    seen = set()
    for raw_id in member_ids or []:
        mid = int(raw_id)
        if mid not in seen:
            seen.add(mid)
            unique_ids.append(mid)

    if not unique_ids:
        raise ValueError("Select at least one member to split the expense.")

    total_cents = int((total * 100).to_integral_exact())
    base_cents, remainder = divmod(total_cents, len(unique_ids))

    splits = []
    for idx, mid in enumerate(unique_ids):
        cents = base_cents + (1 if idx < remainder else 0)
        share = (Decimal(cents) / Decimal(100)).quantize(CENT)
        splits.append((mid, share))

    return splits


def validate_custom_splits(amount, raw_shares_map):
    """Validate non-negative custom shares summing to amount within 0.01.

    Returns list[(member_id, Decimal)] containing members with non-zero shares.
    Raises ValueError on negative, invalid, or mismatched totals.
    """
    total = _parse_money(amount, "Amount")
    if total <= 0:
        raise ValueError("Expense amount must be greater than zero.")
    if not raw_shares_map:
        raise ValueError("Custom split shares are required.")

    parsed = []
    share_sum = Decimal("0.00")
    for raw_member_id, raw_share in raw_shares_map.items():
        if raw_share is None or str(raw_share).strip() == "":
            share = Decimal("0.00")
        else:
            share = _parse_money(raw_share, "Custom share")
        if share < 0:
            raise ValueError("Custom share amounts cannot be negative.")
        share_sum += share
        if share > 0:
            parsed.append((int(raw_member_id), share))

    if not parsed:
        raise ValueError("At least one member must have a share greater than zero.")

    diff = abs(share_sum - total)
    if diff > CENT:
        raise ValueError(
            f"Custom splits sum to {share_sum:.2f}, which does not match "
            f"the expense total of {total:.2f}."
        )

    return parsed


def _simplify_debts(member_entries):
    """Greedy minimum-transfer settlement algorithm using integer cents."""
    creditors = []
    debtors = []

    for entry in member_entries:
        net_cents = int((Decimal(str(entry["net_balance"])) * 100).to_integral_value(
            rounding=ROUND_HALF_UP
        ))
        if net_cents > 0:
            creditors.append(
                {
                    "id": entry["id"],
                    "name": entry["display_name"],
                    "cents": net_cents,
                }
            )
        elif net_cents < 0:
            debtors.append(
                {
                    "id": entry["id"],
                    "name": entry["display_name"],
                    "cents": -net_cents,
                }
            )

    creditors.sort(key=lambda item: (-item["cents"], item["id"]))
    debtors.sort(key=lambda item: (-item["cents"], item["id"]))

    transfers = []
    i = 0
    j = 0
    while i < len(debtors) and j < len(creditors):
        debtor = debtors[i]
        creditor = creditors[j]
        transfer_cents = min(debtor["cents"], creditor["cents"])
        if transfer_cents > 0:
            transfers.append(
                {
                    "from_id": debtor["id"],
                    "from_name": debtor["name"],
                    "to_id": creditor["id"],
                    "to_name": creditor["name"],
                    "amount": round(transfer_cents / 100.0, 2),
                }
            )
        debtor["cents"] -= transfer_cents
        creditor["cents"] -= transfer_cents
        if debtor["cents"] == 0:
            i += 1
        if creditor["cents"] == 0:
            j += 1

    return transfers


def compute_group_balances(group_id):
    """Compute per-member ledger balances, simplified debts, and total spent."""
    members = shared_model.list_members(group_id)
    expenses = shared_model.list_group_expenses(group_id)
    settlements = shared_model.list_settlements(group_id)

    ledger = {}
    for member in members:
        mid = member["id"]
        ledger[mid] = {
            "id": mid,
            "user_id": member.get("user_id"),
            "display_name": member["display_name"],
            "email": member.get("email"),
            "paid": Decimal("0.00"),
            "owed": Decimal("0.00"),
            "settled_out": Decimal("0.00"),
            "settled_in": Decimal("0.00"),
        }

    total_spent = Decimal("0.00")
    for expense in expenses:
        exp_amount = _parse_money(expense["amount"], "Expense amount")
        total_spent += exp_amount
        payer_id = expense["paid_by_member_id"]
        if payer_id in ledger:
            ledger[payer_id]["paid"] += exp_amount
        for split in expense.get("splits", []):
            mid = split["member_id"]
            if mid in ledger:
                ledger[mid]["owed"] += _parse_money(split["share_amount"], "Share")

    for settlement in settlements:
        s_amount = _parse_money(settlement["amount"], "Settlement amount")
        from_id = settlement["from_member_id"]
        to_id = settlement["to_member_id"]
        if from_id in ledger:
            ledger[from_id]["settled_out"] += s_amount
        if to_id in ledger:
            ledger[to_id]["settled_in"] += s_amount

    member_balances = []
    for member in members:
        item = ledger[member["id"]]
        net = item["paid"] - item["owed"] + item["settled_out"] - item["settled_in"]
        member_balances.append(
            {
                "id": item["id"],
                "user_id": item["user_id"],
                "display_name": item["display_name"],
                "email": item["email"],
                "paid": float(item["paid"].quantize(CENT)),
                "owed": float(item["owed"].quantize(CENT)),
                "settled_out": float(item["settled_out"].quantize(CENT)),
                "settled_in": float(item["settled_in"].quantize(CENT)),
                "net_balance": float(net.quantize(CENT)),
            }
        )

    simplified_debts = _simplify_debts(member_balances)

    return {
        "members": member_balances,
        "simplified_debts": simplified_debts,
        "total_spent": float(total_spent.quantize(CENT)),
    }
