"""Where it is kept how names are shown: per list, name and language, in both databases."""
from datetime import date, datetime, timedelta

import pytest

from app.rules import INDIA, Action, today_india
from app.shown_names import WAITS
from app.store import Gone

DAY = date(2026, 12, 25)
EN, HI = "en-IN", "hi-IN"
NOW = 1_800_000_000


def add(item, category="other", day=DAY):
    return Action("add", None, item, 4000, category, day, True)


@pytest.fixture
def mine(store):
    list_id = store.create_visitor(EN)[1]
    store.apply(list_id, [add("rashan"), add("beer", "Daaru")], "seed")
    return list_id


def rows(store):
    with store._db() as db:
        return {tuple(r) for r in db.execute("SELECT list_id, name, language, shown FROM shown_names").fetchall()}


def test_each_language_keeps_its_own_form(store, mine):
    store.save_names(mine, EN, {"rashan": "Groceries"}, NOW)
    store.save_names(mine, HI, {"rashan": "राशन"}, NOW)
    assert store.shown_names(mine, EN, ["rashan", "beer"]) == {"rashan": "Groceries"}
    assert store.shown_names(mine, HI, ["rashan"]) == {"rashan": "राशन"}
    assert store.shown_names(mine, EN, []) == {}
    assert {e.item for e in store.entries(mine, DAY)} == {"rashan", "beer"}


def test_one_list_never_reads_another(store, mine):
    other = store.create_visitor(EN)[1]
    store.save_names(mine, EN, {"rashan": "Groceries"}, NOW)
    assert store.shown_names(other, EN, ["rashan"]) == {}
    assert store.vocabulary(other, EN, DAY) == ([], {})
    assert store.used_names(other, ["rashan"]) == []


def test_the_vocabulary_has_the_names_in_use_since_a_day(store, mine):
    store.apply(mine, [add("old", "Farm", DAY - timedelta(30))], "old")
    shown = {"rashan": "Groceries", "Daaru": "Alcohol", "old": "Old thing", "Farm": "Farm", "asked": "Asked"}
    store.save_names(mine, EN, shown, NOW)
    customs, names = store.vocabulary(mine, EN, DAY - timedelta(14))
    assert customs == store.customs(mine) == ["Farm", "Daaru"]
    assert names == {"rashan": "Groceries", "Daaru": "Alcohol", "Farm": "Farm"}
    assert store.vocabulary(mine, HI, DAY)[1] == {}


def test_only_names_on_the_list_count_as_used(store, mine):
    assert store.used_names(mine, ["beer", "Daaru", "elsewhere", "beer"]) == ["beer", "Daaru"]
    assert store.used_names(mine, []) == []


def test_a_name_is_claimed_once_and_never_again_when_it_is_known(store, mine):
    assert store.claim_names(mine, EN, ["rashan", "rashan", "beer"], NOW) == ["rashan", "beer"]
    assert store.claim_names(mine, EN, ["rashan", "beer"], NOW) == []
    assert store.claim_names(mine, HI, ["rashan"], NOW) == ["rashan"]
    store.save_names(mine, EN, {"rashan": "Groceries"}, NOW)
    assert store.claim_names(mine, EN, ["rashan"], NOW + 10 ** 7) == []


def test_after_failures_the_waits_grow_and_then_it_ends(store, mine):
    now = NOW
    assert store.claim_names(mine, EN, ["rashan"], now) == ["rashan"]
    for wait in WAITS:
        assert store.claim_names(mine, EN, ["rashan"], now + wait - 1) == []
        now += wait
        assert store.claim_names(mine, EN, ["rashan"], now) == ["rashan"]
    assert store.claim_names(mine, EN, ["rashan"], now + 10 ** 7) == []


def test_a_refused_name_may_be_asked_about_once_more(store, mine):
    store.refuse_names(mine, EN, [])
    store.claim_names(mine, EN, ["rashan"], NOW)
    store.refuse_names(mine, EN, ["rashan"])
    assert store.claim_names(mine, EN, ["rashan"], NOW + WAITS[-1] - 1) == []
    assert store.claim_names(mine, EN, ["rashan"], NOW + WAITS[-1]) == ["rashan"]
    store.refuse_names(mine, EN, ["rashan"])
    assert store.claim_names(mine, EN, ["rashan"], NOW + 10 ** 8) == []


def test_a_released_claim_costs_no_try(store, mine):
    store.claim_names(mine, EN, ["rashan"], NOW)
    store.release_names(mine, EN, ["rashan"])
    assert store.claim_names(mine, EN, ["rashan"], NOW) == ["rashan"]


def test_a_deleted_list_takes_no_more_names(store, mine):
    store.save_names(mine, EN, {"rashan": "Groceries"}, NOW)
    store.forget(mine, None)
    assert rows(store) == set()
    for late in (lambda: store.save_names(mine, EN, {"a": "b"}, NOW), lambda: store.claim_names(mine, EN, ["a"], NOW)):
        with pytest.raises(Gone):
            late()
    assert rows(store) == set()


def test_names_move_with_a_list_that_is_merged(store):
    theirs = store.visitor(store.sign_in("anna", store.create_visitor(EN)[0])).list_id
    store.save_names(theirs, EN, {"chai": "Tea"}, NOW)
    token, source = store.create_visitor(EN)
    store.save_names(source, EN, {"chai": "Chai", "beer": "Beer"}, NOW)
    store.sign_in("anna", token)
    assert rows(store) == {(theirs, "chai", EN, "Tea"), (theirs, "beer", EN, "Beer")}


def test_names_without_an_entry_are_cleared_after_some_days(store, mine):
    noon = int(datetime.now(INDIA).timestamp())
    store.save_names(mine, EN, {"rashan": "Groceries", "Daaru": "Alcohol", "gone": "Gone"}, noon)
    store.daily_key(today_india() + timedelta(1))
    assert len(rows(store)) == 3
    store.daily_key(today_india() + timedelta(4))
    assert {row[1] for row in rows(store)} == {"rashan", "Daaru"}


def test_a_name_the_person_chose_is_never_replaced_nor_asked_about(store, mine):
    store.claim_names(mine, EN, ["rashan"], NOW)  # a translation is on its way
    store.choose_names(mine, EN, ["rashan"], NOW)
    store.save_names(mine, EN, {"rashan": "Groceries"}, NOW)
    assert store.shown_names(mine, EN, ["rashan"]) == {"rashan": "rashan"}
    store.release_names(mine, EN, ["rashan"])
    assert store.claim_names(mine, EN, ["rashan"], NOW + 10 ** 7) == []


def test_a_choice_survives_a_merge(store):
    theirs = store.visitor(store.sign_in("anna", store.create_visitor(EN)[0])).list_id
    store.save_names(theirs, EN, {"chai": "Tea", "beer": "Beer"}, NOW)
    store.claim_names(theirs, EN, ["doodh"], NOW)
    token, source = store.create_visitor(EN)
    store.choose_names(source, EN, ["chai"], NOW)
    store.save_names(source, EN, {"beer": "Ale", "doodh": "Milk"}, NOW)
    store.sign_in("anna", token)
    names = ["chai", "beer", "doodh"]
    assert store.shown_names(theirs, EN, names) == {"chai": "chai", "beer": "Beer", "doodh": "Milk"}
    store.save_names(theirs, EN, {"chai": "Tea"}, NOW)
    assert store.shown_names(theirs, EN, ["chai"]) == {"chai": "chai"}


def test_a_release_gives_back_the_wait_too(store, mine):
    store.claim_names(mine, EN, ["rashan"], NOW)
    later = NOW + WAITS[0]
    for _ in range(3):
        assert store.claim_names(mine, EN, ["rashan"], later) == ["rashan"]
        store.release_names(mine, EN, ["rashan"])
