from datetime import date

import pytest

from app.bills import review

TODAY = date(2026, 12, 26)


def draft(**values):
    return review({"kind": "receipt", "total": 525, **values}, {"date": {"confidence": 1}}, TODAY)


@pytest.mark.parametrize("raw,paise", [
    ("1,29,497.00", 12949700), ("Rs. 525", 52500), ("₹525/-", 52500), ("  ₹ 1,000.5 ", 100050)])
def test_printed_money(raw, paise):
    bill = draft(total=raw, items=[dict(amount=raw)])
    assert bill["total"] == bill["items"][0]["amount"] == paise


@pytest.mark.parametrize("raw", [
    "5,25", "1,234,56", "1,2,345", "525.009", "₹525/526", "12 345", "Rs. 1e3", "525 + 10",
    "525.50/-", "-₹525", "₹-525", "Rs. ₹5", "1,00,00,000", "5.2.5", "₹0/-"])
def test_ambiguous_or_invalid_amounts(raw):
    assert draft(total=raw) == {"reason": "bill_missing"}


@pytest.mark.parametrize("raw,iso", [
    ("28/01/26", "2026-01-28"), ("24-12-2026", "2026-12-24"), ("05/06/24", "2024-06-05"),
    ("31/02/26", TODAY.isoformat()), ("28/01-26", TODAY.isoformat())])
def test_day_first_with_check(raw, iso):
    bill = draft(date=raw)
    assert bill["date"] == iso and "date" in bill["check"]
