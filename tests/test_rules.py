from datetime import date

import pytest

from app.rules import InvalidAction, own_category, validate, week_start, own_category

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


@pytest.mark.parametrize("entry_id", [[1], {}, True, 1.0, "1"])
@pytest.mark.parametrize("kind", ["change", "delete"])
def test_entry_id_must_be_a_real_int(kind, entry_id):
    with pytest.raises(InvalidAction):
        one(type=kind, entry_id=entry_id, ids=[1])


@pytest.mark.parametrize("action", ["x", None, []])
def test_each_action_must_be_an_object(action):
    with pytest.raises(InvalidAction):
        validate([action], set(), [], TODAY)


@pytest.mark.parametrize("actions", [None, {}])
def test_actions_must_be_a_list(actions):
    with pytest.raises(InvalidAction):
        validate(actions, set(), [], TODAY)


@pytest.mark.parametrize("value", [["a"], True])
@pytest.mark.parametrize("field", ["item", "category"])
def test_text_fields_must_be_text(field, value):
    with pytest.raises(InvalidAction):
        one(**{field: value})


@pytest.mark.parametrize("named", [True, False])
@pytest.mark.parametrize("said,key", [("Fuel", "fuel"), ("eating out", "eating_out")])
def test_built_in_categories_ignore_case_and_spaces(said, key, named):
    action = one(category=said, user_named_category=named, customs=[said])
    assert (action.category, action.by_user) == (key, named)


def test_long_custom_name_matches_after_cutting():
    stored = "Grandmother eightieth birthday"
    assert len(stored) == 30
    said = "GRANDMOTHER EIGHTIETH BIRTHDAY party"
    assert one(customs=[stored], category=said, user_named_category=True).category == stored


def test_cut_custom_name_has_no_trailing_space():
    action = one(category="a" * 29 + " tail", user_named_category=True)
    assert action.category == "a" * 29


def test_unmatched_category_on_a_change_is_left_alone():
    changed = one(type="change", entry_id=7, ids=[7], item=None, amount=150, category="Zebra")
    assert (changed.category, changed.by_user) == (None, False)


def test_unmatched_category_on_an_add_is_other():
    assert one(category="Zebra", user_named_category=False).category == "other"


def test_change_with_only_an_unmatched_category_is_nothing_to_change():
    with pytest.raises(InvalidAction):
        one(type="change", entry_id=7, ids=[7], item=None, amount=None, category="Zebra")


@pytest.mark.parametrize("said,found", [
    ("Daaru", "Daaru"), ("daaru", "Daaru"), ("ALCOHOL", "Daaru"), ("Farm", "Farm"), ("Goa trip", None), ("", None)])
def test_an_own_category_is_found_by_either_name(said, found):
    # "Farm" is both a stored name and how another one is shown. The stored name wins.
    shown = {"Daaru": "Alcohol", "Khet": "Farm"}
    assert own_category(said, ["Khet", "Daaru", "Farm"], shown) == found
