"""Which list a browser opens after signing in, on both databases."""
from datetime import timedelta

import pytest

from app.rules import today_india
from app.store import Gone
from tests.test_postgres import at_once
from tests.test_store import DAY, add, edit

ANNA, BEN = "anna", "ben"


def items(store, list_id):
    return sorted(entry.item for entry in store.entries(list_id, DAY))


def browser(store, *names, language="hi-IN"):
    """An anonymous browser with these expenses."""
    token, list_id = store.create_visitor(language)
    if names:
        store.apply(list_id, [add(name) for name in names], "seed")
    return token, list_id


def count(store, table):
    with store._db() as db:
        return db.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]


def test_the_first_sign_in_keeps_the_list(store):
    old, mine = browser(store, "chai")
    batch = store.batch(mine, "seed")[0]
    new = store.sign_in(ANNA, old)
    assert store.visitor(old) is None and new != old
    assert store.visitor(new) == (mine, "hi-IN", ANNA)
    store.undo(mine, batch)
    assert items(store, mine) == []


def test_a_new_browser_opens_the_accounts_list(store):
    first = store.sign_in(ANNA, browser(store, "chai")[0])
    mine = store.visitor(first).list_id
    unknown = store.sign_in(ANNA, "")
    empty = store.sign_in(ANNA, browser(store, language="ta-IN")[0])
    assert {store.visitor(token) for token in (first, unknown, empty)} == {(mine, "hi-IN", ANNA)}
    assert count(store, "lists") == 1


def test_both_have_entries(store):
    phone = store.sign_in(ANNA, browser(store, "chai")[0])
    mine = store.visitor(phone).list_id
    store.set_talk(mine, {"question": "mine?"})
    edits = store.edits(mine)
    token, theirs = browser(store)
    batch, _ = store.apply(theirs, [add("auto", category="Goa trip", by_user=True), add("sabzi")], "r")
    store.set_talk(theirs, {"question": "theirs?"})
    store.save_speech(theirs, "a", b"mp3")
    laptop = store.sign_in(ANNA, token)
    assert store.visitor(laptop).list_id == mine
    assert items(store, mine) == ["auto", "chai", "sabzi"]
    assert store.learned(mine) == {"auto": "Goa trip"} and store.customs(mine) == ["Goa trip"]
    assert store.get_talk(mine) == {"question": "mine?"} and store.edits(mine) > edits
    for list_id in (mine, theirs):
        with pytest.raises(Gone):
            store.undo(list_id, batch)
    with pytest.raises(Gone):
        store.apply(theirs, [add()], "late")  # a recording that was still being understood
    assert [count(store, t) for t in ("lists", "batches", "talks", "spoken")] == [1, 1, 1, 0]


def test_the_latest_choice_of_category_wins_after_a_merge(store):
    phone = store.sign_in(ANNA, browser(store)[0])
    mine = store.visitor(phone).list_id
    token, theirs = browser(store)
    store.apply(theirs, [add(category="Older", by_user=True)], "r1")
    store.apply(mine, [add(category="Newer", by_user=True)], "r2")
    store.sign_in(ANNA, token)
    assert store.learned(mine) == {"auto": "Newer"}
    moved = next(e for e in store.entries(mine, DAY) if e.category == "Older")
    store.apply(mine, [edit(moved.id, category="Latest", by_user=True)], "r3")
    assert store.learned(mine) == {"auto": "Latest"}


def test_changing_accounts_never_mixes_their_lists(store):
    anna = store.sign_in(ANNA, browser(store, "chai")[0])
    annas = store.visitor(anna).list_id
    ben = store.sign_in(BEN, anna)
    assert store.visitor(anna) is None and store.visitor(ben) == (None, None, BEN)
    bens = store.start_list(BEN, "ta-IN")
    assert store.visitor(ben) == (bens, "ta-IN", BEN) and bens != annas
    store.apply(bens, [add("petrol")], "r")
    again = store.sign_in(ANNA, ben)
    assert store.visitor(again).list_id == annas
    assert (items(store, annas), items(store, bens)) == (["chai"], ["petrol"])


def test_a_new_account_without_a_list_gets_one_with_the_language(store):
    phone, laptop = store.sign_in(ANNA, ""), store.sign_in(ANNA, "")
    assert store.visitor(phone) == (None, None, ANNA) and count(store, "lists") == 0
    mine = store.start_list(ANNA, "ta-IN")
    assert store.start_list(ANNA, "hi-IN") == mine
    assert store.visitor(phone) == store.visitor(laptop) == (mine, "hi-IN", ANNA)


def test_a_waiting_browser_gets_the_list_another_one_brings(store):
    waiting = store.sign_in(ANNA, "")
    bringing = store.sign_in(ANNA, browser(store, "chai")[0])
    assert store.visitor(waiting) == store.visitor(bringing)


def test_signing_in_again_changes_only_the_token(store):
    first = store.sign_in(ANNA, browser(store, "chai")[0])
    mine = store.visitor(first).list_id
    batch = store.batch(mine, "seed")[0]
    second = store.sign_in(ANNA, first)
    assert store.visitor(first) is None and items(store, mine) == ["chai"]
    assert store.visitor(second).list_id == mine
    store.undo(mine, batch)


def test_signing_out_ends_one_browser(store):
    phone, laptop = store.sign_in(ANNA, browser(store, "chai")[0]), store.sign_in(ANNA, "")
    store.sign_out(phone)
    assert store.visitor(phone) is None and store.visitor(laptop)
    assert items(store, store.visitor(store.sign_in(ANNA, "")).list_id) == ["chai"]


@pytest.mark.parametrize("signed_in", [True, False])
def test_forgetting_leaves_nothing(store, signed_in):
    other = store.sign_in(BEN, browser(store, "petrol")[0])
    token, mine = browser(store, "chai")
    store.set_talk(mine, {"question": "?"})
    store.save_speech(mine, "a", b"mp3")
    store.end_turn(mine, "r", 1, {"kind": "answered"}, None, [])
    store.save_names(mine, "en-IN", {"chai": "Tea"}, 1)
    tokens = [store.sign_in(ANNA, token), store.sign_in(ANNA, "")] if signed_in else [token]
    store.forget(*store.visitor(tokens[0])[::2])
    assert [store.visitor(t) for t in tokens] == [None] * len(tokens)
    assert [count(store, t) for t in ("lists", "accounts", "visitors", "entries", "batches", "talks", "results",
                                      "spoken", "shown_names")] == [1, 1, 1, 1, 1, 0, 0, 0, 0]
    assert items(store, store.visitor(other).list_id) == ["petrol"]
    with pytest.raises(Gone):
        store.apply(mine, [add()], "late")
    assert browser(store)[1] > mine  # a reused number would let a late request write into it


def test_forgetting_before_a_language_is_chosen(store):
    token = store.sign_in(ANNA, "")
    store.forget(None, ANNA)
    assert store.visitor(token) is None and count(store, "accounts") == 0
    with pytest.raises(Gone):
        store.start_list(ANNA, "hi-IN")
    assert count(store, "lists") == 0


def test_two_accounts_cannot_take_the_same_list(store):
    for _ in range(5):
        token, mine = browser(store, "chai")
        a, b = at_once(2, lambda n: store.sign_in((ANNA, BEN)[n], token))
        owners = [t for t in (a, b) if store.visitor(t).list_id == mine]
        assert len(owners) == 1
        for person in (ANNA, BEN):
            store.forget(store.visitor(store.sign_in(person, "")).list_id, person)


def test_many_browsers_sign_in_at_once_and_nothing_is_lost(store):
    tokens = [browser(store, f"item{n}")[0] for n in range(8)]
    new = at_once(8, lambda n: store.sign_in(ANNA, tokens[n]))
    [mine] = {store.visitor(token).list_id for token in new}
    assert items(store, mine) == [f"item{n}" for n in range(8)] and count(store, "lists") == 1


def test_a_save_during_the_merge_is_moved_or_refused(store):
    store.sign_in(ANNA, browser(store, "chai")[0])
    for n in range(8):
        token, theirs = browser(store, f"old{n}")
        new, saved = at_once(2, lambda k: store.sign_in(ANNA, token) if k == 0 else
                             store.apply(theirs, [add(f"late{n}")], "r"))
        mine = store.visitor(new).list_id
        assert isinstance(saved, (tuple, Gone))
        assert (f"late{n}" in items(store, mine)) is isinstance(saved, tuple)


def test_forgetting_while_signing_in_and_saving_stays_consistent(store):
    for n in range(8):
        token, mine = browser(store, "chai")
        results = at_once(3, lambda k: [lambda: store.sign_in(ANNA, token), lambda: store.forget(mine, None),
                                        lambda: store.apply(mine, [add()], "r")][k]())
        assert all(isinstance(r, (str, tuple, Gone, type(None))) for r in results), results
        store.forget(store.visitor(store.sign_in(ANNA, "")).list_id, ANNA)
        assert [count(store, t) for t in ("lists", "entries", "visitors", "accounts")] == [0] * 4


def test_a_waiting_account_offered_many_lists_at_once_keeps_everything(store):
    for n in range(5):
        store.sign_in(f"person{n}", "")
        tokens = [browser(store, f"item{k}")[0] for k in range(4)]
        new = at_once(5, lambda k: store.sign_in(f"person{n}", tokens[k]) if k < 4 else
                      store.start_list(f"person{n}", "ta-IN"))
        [mine] = {store.visitor(token).list_id for token in new[:4]}
        assert mine == new[4] and items(store, mine) == [f"item{k}" for k in range(4)]
    assert count(store, "lists") == 5


def test_browsers_unused_for_400_days_are_signed_out(store, monkeypatch):
    unused, used = store.sign_in(ANNA, browser(store, "chai")[0]), store.sign_in(ANNA, "")
    mine, today = store.visitor(used).list_id, today_india()
    monkeypatch.setattr("app.accounts.today_india", lambda: today + timedelta(1))
    assert store.visitor(used)
    store.daily_key(today + timedelta(400))
    assert count(store, "visitors") == 2
    store.daily_key(today + timedelta(401))
    assert store.visitor(unused) is None and store.visitor(used)
    assert items(store, mine) == ["chai"]
