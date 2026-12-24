from datetime import date

import pytest

from app.rules import InvalidAction, validate, week_start

TODAY = date(2026, 12, 25)


def raw(**over):
    base = dict(type="add", entry_id=None, item="chai", amount=40, category="chai_snacks",
                user_named_category=False, date=None)
    return {**base, **over}


def one(customs=(), ids=(), **over):
    return validate([raw(**over)], set(ids), list(customs), TODAY)[0]


def test_add_converts_money_and_defaults_to_today():
    action = one(amount=40.5)
    assert action.amount_paise == 4050
    assert action.day == TODAY
    assert action.category == "chai_snacks"


def test_add_ignores_invented_id():
    assert one(entry_id=11).entry_id is None


@pytest.mark.parametrize("amount", [0, -5, 1000001, None, True, float("nan"), "abc"])
def test_bad_amounts(amount):
    with pytest.raises(InvalidAction):
        one(amount=amount)


def test_largest_amount_passes():
    assert one(amount=1000000).amount_paise == 100_000_000


@pytest.mark.parametrize("over", [{"date": "2026-12-26"}, {"date": "soon"}, {"item": " "}, {"type": "drop"}])
def test_other_bad_adds(over):
    with pytest.raises(InvalidAction):
        one(**over)


def test_unknown_category_becomes_other():
    assert one(category="Zebra").category == "other"


def test_user_named_category_is_kept_and_reused():
    new = one(category="  Goa   trip ", user_named_category=True)
    assert (new.category, new.by_user) == ("Goa trip", True)
    assert one(customs=["Goa trip"], category="goa TRIP").category == "Goa trip"


def test_change_and_delete_need_a_known_id():
    for kind in ("change", "delete"):
        with pytest.raises(InvalidAction):
            one(type=kind, entry_id=9, ids=[7])


def test_change_needs_something_to_change():
    empty = dict(type="change", entry_id=7, ids=[7], item=None, amount=None, category=None)
    with pytest.raises(InvalidAction):
        one(**empty)
    changed = one(**{**empty, "amount": 150})
    assert (changed.amount_paise, changed.item, changed.day) == (15000, None, None)


def test_week_starts_monday():
    assert week_start(TODAY) == date(2026, 12, 21)
