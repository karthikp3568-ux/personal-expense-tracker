"""Receipt image validation, honest OCR availability detection, and parsing."""

import base64
import io
import os
import re
import shutil
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from PIL import Image, UnidentifiedImageError

ALLOWED_EXTENSIONS = {"png", "jpg", "jpeg", "webp"}
ALLOWED_PIL_FORMATS = {"PNG", "JPEG", "WEBP"}
MAX_FILE_SIZE_BYTES = 8 * 1024 * 1024  # 8 MB

OCR_UNAVAILABLE_WARNING = (
    "Local Tesseract OCR engine is not installed on this server. Your receipt "
    "image was validated — please confirm or enter the details below before saving."
)

CATEGORY_KEYWORDS = {
    "Groceries": (
        "supermarket", "grocery", "groceries", "mart", "dmart", "bigbasket",
        "blinkit", "zepto", "instamart", "fresh", "produce", "vegetable",
        "dairy", "milk", "aldi", "walmart", "whole foods", "trader joe",
    ),
    "Food": (
        "restaurant", "cafe", "coffee", "starbucks", "mcdonald", "kfc",
        "dominos", "pizza", "burger", "swiggy", "zomato", "bakery",
        "diner", "bistro", "kitchen", "lunch", "dinner", "breakfast",
        "barista", "chai", "tea",
    ),
    "Transportation": (
        "uber", "ola", "lyft", "rapido", "taxi", "cab", "metro", "rail",
        "train", "petrol", "diesel", "fuel", "gas station", "shell", "bpcl",
        "hpcl", "iocl", "parking", "toll", "bus", "auto",
    ),
    "Clothing": (
        "apparel", "clothing", "clothes", "zara", "h&m", "nike", "adidas",
        "uniqlo", "myntra", "ajio", "fashion", "shoe", "garment", "wear",
    ),
    "Household": (
        "ikea", "furniture", "hardware", "home depot", "detergent", "cleaning",
        "appliance", "household", "kitchenware", "urban company",
    ),
    "Rent": (
        "rent", "lease", "landlord", "apartment", "housing", "maintenance fee",
    ),
    "Bills and Taxes": (
        "electricity", "power", "water", "broadband", "internet", "wifi",
        "airtel", "jio", "vodafone", "mobile", "recharge", "utility", "tax",
        "insurance", "netflix", "spotify", "aws", "billing", "invoice",
    ),
    "Vacations": (
        "hotel", "resort", "airbnb", "flight", "airline", "indigo", "vistara",
        "makemytrip", "booking.com", "expedia", "vacation", "tour", "travel",
    ),
}

_TOTAL_LINE_RE = re.compile(
    r"(grand\s*total|net\s*total|total\s*amount|amount\s*due|balance\s*due|total\s*paid|\btotal\b|\bpaid\b)",
    re.IGNORECASE,
)
_AMOUNT_RE = re.compile(
    r"(?:₹|rs\.?|inr|usd|eur|gbp|\$|€|£)?\s*(\d{1,3}(?:,\d{3})+(?:\.\d{1,2})|\d+(?:\.\d{2})|\d+(?:,\d{3})+)",
    re.IGNORECASE,
)
_DATE_ISO_RE = re.compile(r"(?<!\d)(20\d{2})[-/](\d{1,2})[-/](\d{1,2})(?!\d)")
_DATE_DMY_RE = re.compile(r"(?<!\d)(\d{1,2})[/-](\d{1,2})[/-](20\d{2})(?!\d)")
_DATE_COMPACT_RE = re.compile(r"(?<!\d)(20\d{2})(\d{2})(\d{2})(?!\d)")

_SKIP_MERCHANT_WORDS = (
    "tax invoice", "invoice", "receipt", "cash memo", "gstin", "gst no",
    "thank you", "welcome", "bill no", "order no", "date", "time", "tel",
    "phone", "subtotal", "total", "change", "card", "cash", "upi",
)


def _allowed_extension(filename):
    if not filename or "." not in filename:
        return False
    ext = filename.rsplit(".", 1)[1].lower()
    return ext in ALLOWED_EXTENSIONS


def _check_tesseract_available():
    """Return (available_bool, pytesseract_module_or_None)."""
    try:
        import pytesseract
    except ImportError:
        return False, None

    cmd = getattr(pytesseract.pytesseract, "tesseract_cmd", "tesseract")
    if shutil.which("tesseract") or (cmd and os.path.isfile(cmd)):
        return True, pytesseract
    return False, None


def _suggest_category(text):
    """Suggest one of the 9 app categories from OCR text or filename hints."""
    lowered = str(text or "").lower()
    if not lowered:
        return "Miscellaneous"
    for category, keywords in CATEGORY_KEYWORDS.items():
        if any(kw in lowered for kw in keywords):
            return category
    return "Miscellaneous"


def _parse_date_candidate(text):
    """Extract a valid YYYY-MM-DD date string from text or return empty string."""
    for match in _DATE_ISO_RE.finditer(text):
        y, m, d = int(match.group(1)), int(match.group(2)), int(match.group(3))
        try:
            return date(y, m, d).isoformat()
        except ValueError:
            continue

    for match in _DATE_DMY_RE.finditer(text):
        a, b, y = int(match.group(1)), int(match.group(2)), int(match.group(3))
        # Prefer DD/MM/YYYY, fall back to MM/DD/YYYY if day/month swapped.
        for day_val, month_val in ((a, b), (b, a)):
            try:
                return date(y, month_val, day_val).isoformat()
            except ValueError:
                continue

    for match in _DATE_COMPACT_RE.finditer(text):
        y, m, d = int(match.group(1)), int(match.group(2)), int(match.group(3))
        try:
            parsed = date(y, m, d)
            if 2000 <= parsed.year <= date.today().year + 1:
                return parsed.isoformat()
        except ValueError:
            continue

    return ""


def _parse_decimal_amount(raw):
    cleaned = str(raw or "").replace(",", "").strip()
    try:
        val = Decimal(cleaned).quantize(Decimal("0.01"))
        if Decimal("0.01") <= val <= Decimal("99999999.99"):
            return val
    except (InvalidOperation, ValueError):
        return None
    return None


def _parse_amount_from_text(text):
    """Extract receipt total amount: prefer lines mentioning Total, else largest match."""
    total_candidates = []
    all_candidates = []

    for line in text.splitlines():
        line_clean = line.strip()
        if not line_clean:
            continue
        is_total_line = bool(_TOTAL_LINE_RE.search(line_clean))
        for match in _AMOUNT_RE.finditer(line_clean):
            val = _parse_decimal_amount(match.group(1))
            if val is None:
                continue
            all_candidates.append(val)
            if is_total_line:
                total_candidates.append(val)

    if total_candidates:
        return f"{max(total_candidates):.2f}"
    if all_candidates:
        return f"{max(all_candidates):.2f}"
    return ""


def _parse_merchant_from_text(text):
    """Pick the most plausible merchant line near the top of OCR text."""
    for line in text.splitlines()[:10]:
        candidate = re.sub(r"\s+", " ", line).strip(" -:*#|")
        if len(candidate) < 3 or len(candidate) > 80:
            continue
        lowered = candidate.lower()
        if any(word in lowered for word in _SKIP_MERCHANT_WORDS):
            continue
        if sum(ch.isalpha() for ch in candidate) < 3:
            continue
        return candidate
    return ""


def _extract_filename_hints(filename):
    """Extract honest date, amount, merchant, and category hints from filename."""
    stem = os.path.splitext(os.path.basename(filename or ""))[0]
    tx_date = _parse_date_candidate(stem)

    # Remove recognized date fragments so digits in dates aren't mistaken for amounts.
    stripped = _DATE_ISO_RE.sub(" ", stem)
    stripped = _DATE_DMY_RE.sub(" ", stripped)
    stripped = _DATE_COMPACT_RE.sub(" ", stripped)

    amount = ""
    amt_match = re.search(
        r"(?:rs|inr|usd|eur|amt|total)?[_\-\s]*(?<!\d)(\d+\.\d{2})(?!\d)",
        stripped,
        re.IGNORECASE,
    )
    if amt_match:
        val = _parse_decimal_amount(amt_match.group(1))
        if val is not None:
            amount = f"{val:.2f}"
    else:
        curr_match = re.search(
            r"(?:^|[_\-\s])(?:rs|inr|usd|eur|gbp)[_\-\s]*(\d{1,7})(?!\d)",
            stripped,
            re.IGNORECASE,
        )
        if curr_match:
            val = _parse_decimal_amount(curr_match.group(1))
            if val is not None:
                amount = f"{val:.2f}"

    tokens = re.split(r"[_\-\s]+", stripped)
    words = [
        tok for tok in tokens
        if tok.isalpha()
        and len(tok) >= 2
        and tok.lower() not in {"receipt", "invoice", "bill", "scan", "img", "photo", "rs", "inr"}
    ]
    merchant = " ".join(w.title() for w in words[:4]) if words else ""
    category = _suggest_category(stem.replace("_", " ").replace("-", " "))
    return merchant, amount, tx_date, category


def build_preview_data_uri(raw_bytes, pil_format):
    """Return a safe data URI for previewing a small validated image."""
    mime_map = {"PNG": "image/png", "JPEG": "image/jpeg", "WEBP": "image/webp"}
    mime = mime_map.get(pil_format, "image/png")
    if len(raw_bytes) > 4 * 1024 * 1024:
        return ""
    encoded = base64.b64encode(raw_bytes).decode("ascii")
    return f"data:{mime};base64,{encoded}"


def extract_receipt_data(file_storage):
    """Validate an uploaded receipt image with Pillow and run OCR if available.

    Never fabricates OCR output when Tesseract is unavailable.
    """
    filename = getattr(file_storage, "filename", "") or ""
    if not file_storage or not filename:
        return {
            "ok": False,
            "error": "Please select a receipt image file to upload.",
            "ocr_available": False,
        }

    if not _allowed_extension(filename):
        return {
            "ok": False,
            "error": "Unsupported file type. Allowed formats: PNG, JPG, JPEG, WEBP.",
            "ocr_available": False,
        }

    stream = getattr(file_storage, "stream", file_storage)
    try:
        stream.seek(0)
    except Exception:
        pass
    raw_bytes = stream.read(MAX_FILE_SIZE_BYTES + 1)
    size_bytes = len(raw_bytes)

    if size_bytes == 0:
        return {
            "ok": False,
            "error": "The uploaded receipt image is empty.",
            "ocr_available": False,
        }
    if size_bytes > MAX_FILE_SIZE_BYTES:
        return {
            "ok": False,
            "error": "Receipt image exceeds the maximum allowed size of 8 MB.",
            "ocr_available": False,
        }

    Image.MAX_IMAGE_PIXELS = 20_000_000
    try:
        with Image.open(io.BytesIO(raw_bytes)) as img:
            img_format = (img.format or "").upper()
            width, height = img.size
            if width > 6000 or height > 6000:
                return {
                    "ok": False,
                    "error": "Receipt image dimensions exceed 6000×6000 pixels.",
                    "ocr_available": False,
                }
            img.verify()
    except (UnidentifiedImageError, OSError, SyntaxError, Image.DecompressionBombError):
        return {
            "ok": False,
            "error": "The uploaded file is not a valid or readable image.",
            "ocr_available": False,
        }

    if img_format not in ALLOWED_PIL_FORMATS:
        return {
            "ok": False,
            "error": "Invalid image format detected. Allowed formats: PNG, JPG, JPEG, WEBP.",
            "ocr_available": False,
        }

    image_info = {
        "format": img_format,
        "width": width,
        "height": height,
        "size_bytes": size_bytes,
    }
    preview_uri = build_preview_data_uri(raw_bytes, img_format)
    ocr_available, pytesseract_mod = _check_tesseract_available()

    if ocr_available and pytesseract_mod is not None:
        try:
            with Image.open(io.BytesIO(raw_bytes)) as img_ocr:
                rgb_img = img_ocr.convert("RGB")
                raw_text = pytesseract_mod.image_to_string(rgb_img) or ""
        except Exception as exc:
            merchant, amount, tx_date, category = _extract_filename_hints(filename)
            return {
                "ok": True,
                "error": None,
                "ocr_available": False,
                "warning": (
                    f"OCR processing failed ({exc.__class__.__name__}). Your receipt image "
                    "was validated — please confirm or enter the details below before saving."
                ),
                "raw_text": "",
                "merchant": merchant,
                "amount": amount,
                "transaction_date": tx_date or datetime.today().date().isoformat(),
                "category": category,
                "description": merchant or "",
                "filename": os.path.basename(filename),
                "image_info": image_info,
                "preview_uri": preview_uri,
                "hints_source": "filename" if any((merchant, amount, tx_date)) else "none",
            }

        merchant = _parse_merchant_from_text(raw_text)
        amount = _parse_amount_from_text(raw_text)
        tx_date = _parse_date_candidate(raw_text)
        category = _suggest_category(raw_text)
        if not tx_date:
            _, fn_amount, fn_date, fn_cat = _extract_filename_hints(filename)
            tx_date = fn_date or date.today().isoformat()
            if not amount:
                amount = fn_amount
            if category == "Miscellaneous" and fn_cat != "Miscellaneous":
                category = fn_cat

        return {
            "ok": True,
            "error": None,
            "ocr_available": True,
            "warning": None,
            "raw_text": raw_text.strip(),
            "merchant": merchant,
            "amount": amount,
            "transaction_date": tx_date,
            "category": category,
            "description": merchant or "",
            "filename": os.path.basename(filename),
            "image_info": image_info,
            "preview_uri": preview_uri,
            "hints_source": "ocr",
        }

    # Tesseract is NOT installed: return honest warning + optional filename hints.
    merchant, amount, tx_date, category = _extract_filename_hints(filename)
    has_hints = any((merchant, amount, tx_date))
    return {
        "ok": True,
        "error": None,
        "ocr_available": False,
        "warning": OCR_UNAVAILABLE_WARNING,
        "raw_text": "",
        "merchant": merchant,
        "amount": amount,
        "transaction_date": tx_date or date.today().isoformat(),
        "category": category,
        "description": merchant or "",
        "filename": os.path.basename(filename),
        "image_info": image_info,
        "preview_uri": preview_uri,
        "hints_source": "filename" if has_hints else "none",
    }
