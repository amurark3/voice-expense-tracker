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


def test_printed_adjustments_in_paise():
    from app.bill_reader import FIELDS
    assert {"taxes", "service", "delivery", "tip", "round_off", "discount"} <= FIELDS.keys()
    rows = [dict(amount=n) for n in [152.38, 200, 76.19, 23.81, 47.62]]
    bill = draft(items=rows, taxes=[12.50, "Rs. 12.50"])
    assert sum(r["amount"] for r in bill["items"]) + bill["extras"] == bill["total"]
    assert bill["has_extras"] and not bill["incomplete"]
    assert draft(service=10, delivery=22, tip=5, round_off="-0.50", discount=50)["extras"] == -1350
    assert draft(discount=-10, taxes=5)["extras"] == -500
    assert not draft(taxes=[], service=0, discount=0)["has_extras"]


@pytest.mark.parametrize("fields", [
    dict(items=[{}, {"amount": 50}]), dict(items=[{"amount": 5}] * 51),
    dict(taxes=[12, None]), dict(discount="?"), dict(round_off="0.345"), dict(incomplete=True)])
def test_unreadable_adjustments_and_dropped_rows(fields):
    assert draft(**fields)["incomplete"]


def test_restrict_suggestions_to_prompt_categories():
    from app.bill_reader import FIELDS
    from app.rules import CATEGORIES
    assert FIELDS["category"]["enum"] == list(CATEGORIES)
    assert all(description in FIELDS["category"]["description"] for description in CATEGORIES.values())
    assert draft(category="fuel")["category"] == "fuel"
    for invalid in ("gas", {}, None, ["fuel"]):
        assert draft(category=invalid)["category"] == "other"
