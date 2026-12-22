"""CSV and JSON export/import helpers with strict row-level validation."""

import csv
import io
import json
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from app.constants import CATEGORIES

MAX_IMPORT_ROWS = 2000


def _sanitize_csv_cell(value):
    """Prevent CSV formula injection in spreadsheet applications."""
    text = str(value if value is not None else "")
    if text and text[0] in ("=", "+", "-", "@", "\t", "\r"):
        return "'" + text
    return text


def _format_date(value):
    if isinstance(value, date):
        return value.isoformat()
    return str(value or "")[:10]


def build_csv_export(transactions):
    """Serialize transaction dicts into a UTF-8 CSV string."""
    output = io.StringIO()
    writer = csv.writer(output, lineterminator="\n")
    writer.writerow(["date", "category", "description", "amount"])
    for tx in transactions:
        amount = Decimal(str(tx.get("amount", 0))).quantize(Decimal("0.01"))
        writer.writerow(
            [
                _format_date(tx.get("transaction_date")),
                _sanitize_csv_cell(tx.get("category", "")),
                _sanitize_csv_cell(tx.get("description", "")),
                f"{amount:.2f}",
            ]
        )
    return output.getvalue()


def build_json_export(transactions):
    """Serialize transaction dicts into a formatted JSON string."""
    payload = []
    for tx in transactions:
        amount = float(Decimal(str(tx.get("amount", 0))).quantize(Decimal("0.01")))
        payload.append(
            {
                "id": tx.get("id"),
                "date": _format_date(tx.get("transaction_date")),
                "category": tx.get("category", ""),
                "description": tx.get("description", ""),
                "amount": amount,
            }
        )
    return json.dumps(payload, indent=2)


MAX_CSV_BYTES = 8 * 1024 * 1024


def _decode_stream(file_stream):
    """Read a binary or text stream safely (bounded to 8 MB) into a UTF-8 StringIO buffer."""
    raw = file_stream.read(MAX_CSV_BYTES + 1)
    if len(raw) > MAX_CSV_BYTES:
        raise ValueError("CSV file exceeds the maximum allowed size of 8 MB.")
    if isinstance(raw, bytes):
        text = raw.decode("utf-8-sig", errors="replace")
    else:
        text = str(raw).lstrip("\ufeff")
    return io.StringIO(text)


def _normalize_row_keys(row):
    """Lowercase and strip CSV header names, mapping common aliases."""
    aliases = {
        "transaction_date": "date",
        "tx_date": "date",
        "note": "description",
        "memo": "description",
        "desc": "description",
    }
    normalized = {}
    for key, val in row.items():
        if key is None:
            continue
        clean_key = key.strip().lower()
        canonical = aliases.get(clean_key, clean_key)
        normalized[canonical] = (val or "").strip()
    return normalized


def parse_csv_import(file_stream):
    """Validate uploaded expense CSV rows and return (valid_rows, error_rows).

    Each valid row dict contains:
        transaction_date (date), category (str), description (str), amount (Decimal)
    Each error row dict contains:
        row_number (int), error (str), raw (dict)
    """
    text_stream = _decode_stream(file_stream)
    reader = csv.DictReader(text_stream)

    if not reader.fieldnames:
        return [], [
            {"row_number": 0, "error": "CSV file is empty or missing headers.", "raw": {}}
        ]

    header_set = set()
    for name in reader.fieldnames:
        if name is None:
            continue
        k = name.strip().lower()
        header_set.add(
            {
                "transaction_date": "date",
                "tx_date": "date",
                "note": "description",
                "memo": "description",
                "desc": "description",
            }.get(k, k)
        )

    required = {"date", "category", "description", "amount"}
    missing = sorted(required - header_set)
    if missing:
        return [], [
            {
                "row_number": 0,
                "error": f"Missing required CSV column(s): {', '.join(missing)}.",
                "raw": {},
            }
        ]

    valid_rows = []
    error_rows = []
    category_lookup = {cat.lower(): cat for cat in CATEGORIES}

    for row_number, raw_row in enumerate(reader, start=2):
        if row_number - 1 > MAX_IMPORT_ROWS:
            error_rows.append(
                {
                    "row_number": row_number,
                    "error": f"Maximum import limit of {MAX_IMPORT_ROWS} rows exceeded.",
                    "raw": {},
                }
            )
            break

        data = _normalize_row_keys(raw_row)
        if not any(data.values()):
            continue

        row_errors = []

        # Validate date (strict YYYY-MM-DD)
        raw_date = data.get("date", "")
        parsed_date = None
        try:
            parsed_date = datetime.strptime(raw_date, "%Y-%m-%d").date()
        except ValueError:
            row_errors.append(
                f"Invalid date '{raw_date}' (expected YYYY-MM-DD)."
            )

        # Validate category against approved list
        raw_cat = data.get("category", "")
        canonical_cat = category_lookup.get(raw_cat.lower())
        if not canonical_cat:
            row_errors.append(f"Unapproved category '{raw_cat}'.")

        # Validate non-empty description
        description = data.get("description", "")
        if not description:
            row_errors.append("Description cannot be empty.")
        elif len(description) > 255:
            row_errors.append("Description must be 255 characters or fewer.")

        # Validate positive Decimal amount
        raw_amount = data.get("amount", "")
        cleaned_amount = raw_amount.replace("$", "").replace(",", "").strip()
        parsed_amount = None
        try:
            parsed_amount = Decimal(cleaned_amount).quantize(Decimal("0.01"))
            if parsed_amount <= 0:
                row_errors.append("Amount must be greater than zero.")
            elif parsed_amount > Decimal("9999999999.99"):
                row_errors.append("Amount exceeds maximum allowed value.")
        except (InvalidOperation, ValueError):
            row_errors.append(f"Invalid amount '{raw_amount}'.")

        if row_errors:
            error_rows.append(
                {
                    "row_number": row_number,
                    "error": " ".join(row_errors),
                    "raw": data,
                }
            )
        else:
            valid_rows.append(
                {
                    "transaction_date": parsed_date,
                    "category": canonical_cat,
                    "description": description,
                    "amount": parsed_amount,
                }
            )

    return valid_rows, error_rows
