"""Data-health metrics for a set of imported places."""
import re


def _key_name_addr(r):
    n = re.sub(r"\s+", " ", (r.get("title") or "").strip().lower())
    a = re.sub(r"\s+", " ", (r.get("address") or "").strip().lower())
    return (n, a) if n and a else None


def count_duplicates(rows):
    """A row is a duplicate if an earlier row has the same phone or same name+address."""
    seen_phone, seen_na, dups = set(), set(), 0
    for r in rows:
        p = re.sub(r"\D", "", r.get("phone_norm") or r.get("phone") or "")
        na = _key_name_addr(r)
        dup = (p and p in seen_phone) or (na and na in seen_na)
        if dup:
            dups += 1
        if p:
            seen_phone.add(p)
        if na:
            seen_na.add(na)
    return dups


def pct(n, total):
    return round(100.0 * n / total, 1) if total else 0.0


def compute_health(rows, status="done", error=None, duration_s=None, missing_columns=None):
    n = len(rows)
    has = lambda k: sum(1 for r in rows if (r.get(k) not in (None, "")))
    with_phone = has("phone")
    zero_reviews = sum(1 for r in rows if not r.get("review_count"))
    valid_phone = sum(1 for r in rows if r.get("phone_valid"))
    h = {
        "total_rows": n,
        "duplicates": count_duplicates(rows),
        "pct_phone": pct(with_phone, n),
        "pct_website": pct(has("website"), n),
        "pct_email": pct(has("email"), n),
        "pct_rating": pct(has("rating"), n),
        "pct_review_count": pct(sum(1 for r in rows if r.get("review_count")), n),
        "pct_open_hours": pct(has("open_hours"), n),
        "pct_zero_or_empty_reviews": pct(zero_reviews, n),
        "pct_valid_indian_phone": pct(valid_phone, with_phone) if with_phone else 0.0,
        "duration_s": duration_s,
        "error": error,
        "missing_columns": missing_columns or [],
    }
    h["verdict"] = verdict(h, status)
    return h


def verdict(h, status):
    n = h["total_rows"]
    if status == "failed":
        return f"Scraper problem: run failed ({h.get('error') or 'unknown error'}), see log"
    if status in ("queued", "running"):
        return "Run in progress"
    if n == 0:
        return "Scraper problem: 0 rows, see log"
    rev = (f"review counts look valid ({h['pct_zero_or_empty_reviews']}% zero/empty)"
           if h["pct_zero_or_empty_reviews"] < 50
           else f"review counts look broken ({h['pct_zero_or_empty_reviews']}% zero/empty)")
    base = f"{n} rows, phone {h['pct_phone']:.0f}%, website {h['pct_website']:.0f}%, {rev}"
    if h["pct_phone"] < 30 or h["pct_zero_or_empty_reviews"] >= 50:
        return f"Scraper partly working: {base}"
    return f"Scraper working: {base}"
