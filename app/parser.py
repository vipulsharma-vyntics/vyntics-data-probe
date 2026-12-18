"""CSV parsing + phone normalisation. Column names follow the scraper README."""
import csv
import re
import sys
from dataclasses import dataclass, field

csv.field_size_limit(sys.maxsize)

# canonical field -> accepted header names (first is the README name)
COLUMN_ALIASES = {
    "title": ["title", "name"],
    "category": ["category", "categories"],
    "address": ["address", "complete_address"],
    "phone": ["phone"],
    "website": ["website", "web_site"],
    "review_count": ["review_count"],
    "review_rating": ["review_rating", "rating"],
    "open_hours": ["open_hours"],
    "emails": ["emails", "email"],
    "link": ["link"],
}
# emails is only expected when -email was used
OPTIONAL = {"emails"}


@dataclass
class ParseResult:
    rows: list = field(default_factory=list)
    missing_columns: list = field(default_factory=list)


def to_int(v):
    if v is None:
        return None
    s = re.sub(r"[,\s]", "", str(v))
    if not re.fullmatch(r"\d+(\.0+)?", s):
        return None
    return int(float(s))


def to_float(v):
    try:
        s = str(v).strip().replace(",", ".")
        return float(s) if s else None
    except ValueError:
        return None


def is_empty_value(v):
    return v is None or str(v).strip().lower() in ("", "null", "none", "{}", "[]", "nan")


def normalize_indian_phone(raw):
    """Return (+91XXXXXXXXXX, True) if it looks like a valid Indian number, else (digits_or_None, False)."""
    if is_empty_value(raw):
        return None, False
    s = str(raw).strip()
    digits = re.sub(r"\D", "", s)
    if not digits:
        return None, False
    d = digits
    if s.startswith("+") or s.startswith("00"):
        if s.startswith("00"):
            d = d[2:]
        if d.startswith("91"):
            d = d[2:]
        else:
            return digits, False  # foreign number
    else:
        if d.startswith("91") and len(d) == 12:
            d = d[2:]
        elif d.startswith("0"):
            d = d[1:]
    # toll-free 1800 / 1860 numbers (10-11 digits starting 1800)
    if re.fullmatch(r"1800\d{6,7}", d):
        return "+91" + d, True
    # mobile: 10 digits starting 6-9; landline incl. STD code: 10 digits starting 1-5
    if re.fullmatch(r"[6-9]\d{9}", d) or re.fullmatch(r"[1-5]\d{9}", d):
        return "+91" + d, True
    return digits, False


def parse_csv(path) -> ParseResult:
    res = ParseResult()
    with open(path, newline="", encoding="utf-8-sig", errors="replace") as f:
        reader = csv.DictReader(f)
        headers = [h.strip() for h in (reader.fieldnames or [])]
        reader.fieldnames = headers
        colmap = {}
        for canon, aliases in COLUMN_ALIASES.items():
            for a in aliases:
                if a in headers:
                    colmap[canon] = a
                    break
            else:
                res.missing_columns.append(canon)
        for raw in reader:
            def g(k):
                c = colmap.get(k)
                return (raw.get(c) or "").strip() if c else ""
            phone_raw = g("phone")
            norm, valid = normalize_indian_phone(phone_raw)
            res.rows.append({
                "title": g("title"),
                "category": g("category"),
                "address": g("address"),
                "phone": phone_raw,
                "phone_norm": norm if valid else None,
                "phone_valid": 1 if valid else 0,
                "website": g("website"),
                "review_count": to_int(g("review_count")),
                "rating": to_float(g("review_rating")),
                "open_hours": "" if is_empty_value(g("open_hours")) else g("open_hours"),
                "email": "" if is_empty_value(g("emails")) else g("emails"),
                "link": g("link"),
            })
    return res
