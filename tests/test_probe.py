from pathlib import Path

import pytest

from app.health import compute_health, count_duplicates, verdict
from app.parser import normalize_indian_phone, parse_csv, to_int

FX = Path(__file__).parent / "fixtures"


@pytest.mark.parametrize("raw,expected,valid", [
    ("+91 98290 12345", "+919829012345", True),
    ("098290 12345", "+919829012345", True),
    ("9829012345", "+919829012345", True),
    ("91 9829012345", "+919829012345", True),
    ("0141 234 5678", "+911412345678", True),
    ("1800 123 4567", "+9118001234567", True),
    ("+1 415 555 0100", None, False),
    ("12345", None, False),
    ("", None, False),
])
def test_phone(raw, expected, valid):
    norm, ok = normalize_indian_phone(raw)
    assert ok is valid
    if valid:
        assert norm == expected


def test_to_int():
    assert to_int("1,204") == 1204
    assert to_int("") is None
    assert to_int("abc") is None
    assert to_int("0") == 0


def test_parse_sample():
    res = parse_csv(FX / "sample.csv")
    assert len(res.rows) == 5
    assert res.missing_columns == []
    r0 = res.rows[0]
    assert r0["title"] == "Iron Gym" and r0["review_count"] == 1204
    assert r0["phone_norm"] == "+919829012345" and r0["email"] == "info@irongym.in"
    assert res.rows[1]["open_hours"] == ""
    assert res.rows[4]["phone_valid"] == 0


def test_parse_renamed_and_missing():
    res = parse_csv(FX / "renamed_cols.csv")
    assert res.rows[0]["title"] == "Solo Gym"
    assert res.rows[0]["website"] == "https://solo.example"
    assert res.rows[0]["rating"] == 4.5
    assert "review_count" in res.missing_columns and "open_hours" in res.missing_columns


def test_duplicates():
    rows = parse_csv(FX / "sample.csv").rows
    # row2 shares phone with row1; row4 shares name+address (whitespace-normalised) with row3
    assert count_duplicates(rows) == 2


def test_health_numbers():
    rows = parse_csv(FX / "sample.csv").rows
    h = compute_health(rows, "done", None, 42.0)
    assert h["total_rows"] == 5 and h["duplicates"] == 2
    assert h["pct_phone"] == 80.0          # 4 of 5
    assert h["pct_website"] == 40.0
    assert h["pct_email"] == 20.0
    assert h["pct_rating"] == 80.0
    assert h["pct_open_hours"] == 40.0
    assert h["pct_zero_or_empty_reviews"] == 40.0   # 0 and empty
    assert h["pct_valid_indian_phone"] == 75.0      # 3 of 4 phones
    assert h["verdict"].startswith("Scraper working: 5 rows, phone 80%, website 40%")


def test_verdicts():
    assert verdict({"total_rows": 0}, "done") == "Scraper problem: 0 rows, see log"
    h = compute_health([], "failed", "boom")
    assert "Scraper problem" in h["verdict"] and "boom" in h["verdict"]
    bad = [{"title": "a", "phone": "9829012345", "phone_valid": 1, "review_count": 0}] * 4
    assert "broken" in compute_health(bad)["verdict"]


def test_validation():
    from app.runner import RunError, validate
    assert validate("gyms in Jaipur", 1, False, "3m")
    for args in [("x", 3, False, "3m"), ("", 1, False, "3m"), ("x", 1, False, "1h"), ("a\nb", 1, False, "3m")]:
        with pytest.raises(RunError):
            validate(*args)
