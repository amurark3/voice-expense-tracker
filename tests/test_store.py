import threading
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta

import pytest

from app.rules import Action, today_india
from app.store import Gone, UndoConflict

DAY = date(2026, 12, 25)


def add(item="auto", paise=12000, **over):
    return Action(**{**dict(type="add", entry_id=None, item=item, amount_paise=paise,
                            category="local_travel", day=DAY, by_user=False), **over})


def edit(entry_id, **over):
    return Action(**{**dict(type="change", entry_id=entry_id, item=None, amount_paise=None,
                            category=None, day=None, by_user=False), **over})


def test_visitor_round_trip(store):
    token, list_id = store.create_visitor("hi-IN")
    assert store.visitor(token) == (list_id, "hi-IN", None)
    store.set_language(list_id, "ta-IN")
    assert store.visitor(token) == (list_id, "ta-IN", None)
    assert store.visitor("nope") is None
    with store._db() as db:
        assert token not in str(db.execute("SELECT token_hash FROM visitors").fetchall()[0][0])


def test_undo_adds(store):
    _, mine = store.create_visitor("hi-IN")
    batch, changes = store.apply(mine, [add(), add("chai", 4000)], "r1")
    assert len(changes) == 2
    store.undo(mine, batch)
    assert store.entries(mine, DAY) == []


def test_undo_change_and_delete(store):
    _, mine = store.create_visitor("hi-IN")
    store.apply(mine, [add()], "r1")
    entry = store.entries(mine, DAY)[0]
    batch, changes = store.apply(mine, [edit(entry.id, amount_paise=15000)], "r2")
    assert (changes[0].before.amount_paise, changes[0].after.amount_paise) == (12000, 15000)
    store.undo(mine, batch)
    assert store.entries(mine, DAY)[0].amount_paise == 12000
    batch, _ = store.apply(mine, [edit(entry.id, type="delete")], "r3")
    assert store.entries(mine, DAY) == []
    store.undo(mine, batch)
    assert store.entries(mine, DAY)[0].item == "auto"


def test_batch_is_all_or_nothing_and_private(store):
    _, mine = store.create_visitor("hi-IN")
    _, other = store.create_visitor("hi-IN")
    batch, _ = store.apply(other, [add()], "r1")
    theirs = store.entries(other, DAY)[0]
    with pytest.raises(KeyError):
        store.apply(mine, [add("chai"), edit(theirs.id, amount_paise=1)], "r2")
    assert store.entries(mine, DAY) == []
    with pytest.raises(KeyError):
        store.undo(mine, batch)


def test_same_request_saves_once(store):
    _, mine = store.create_visitor("hi-IN")
    assert store.apply(mine, [add()], "r1") == store.apply(mine, [add()], "r1")
    assert len(store.entries(mine, DAY)) == 1


def test_undo_refuses_after_newer_edit(store):
    _, mine = store.create_visitor("hi-IN")
    first, _ = store.apply(mine, [add()], "r1")
    entry = store.entries(mine, DAY)[0]
    store.apply(mine, [edit(entry.id, amount_paise=15000)], "r2")
    with pytest.raises(UndoConflict):
        store.undo(mine, first)
    assert store.entries(mine, DAY)[0].amount_paise == 15000


def test_learned_and_custom_categories(store):
    _, mine = store.create_visitor("hi-IN")
    batch, _ = store.apply(mine, [add(category="Goa trip", by_user=True), add("chai")], "r1")
    assert store.learned(mine) == {"auto": "Goa trip"}
    assert store.customs(mine) == ["Goa trip"]
    store.undo(mine, batch)
    assert store.learned(mine) == {}


def test_usage_limit_resets_daily(store):
    assert [store.use("rec", "a", DAY, 2) for _ in range(3)] == [True, True, False]
    assert store.use("rec", "a", date(2026, 12, 26), 2)


def test_talk(store):
    _, mine = store.create_visitor("hi-IN")
    assert store.get_talk(mine) is None
    store.set_talk(mine, {"question": "?"})
    assert store.get_talk(mine) == {"question": "?"}
    store.clear_talk(mine)
    assert store.get_talk(mine) is None


@pytest.mark.parametrize("kinds", [("change", "change"), ("change", "delete")])
def test_undo_batch_with_two_actions_on_one_entry(store, kinds):
    _, mine = store.create_visitor("hi-IN")
    store.apply(mine, [add()], "r1")
    entry = store.entries(mine, DAY)[0]
    actions = [edit(entry.id, type=kind, amount_paise=paise)
               for kind, paise in zip(kinds, (13000, 14000))]
    batch, _ = store.apply(mine, actions, "r2")
    store.undo(mine, batch)
    restored = store.entries(mine, DAY)
    assert [(e.id, e.item, e.amount_paise) for e in restored] == [(entry.id, "auto", 12000)]


@pytest.mark.parametrize("last", ["change", "delete"])
def test_undo_batch_that_adds_then_touches_the_entry(store, last):
    _, mine = store.create_visitor("hi-IN")
    batch, changes = store.apply(mine, [add(), edit(1, type=last, amount_paise=1)], "r1")
    assert changes[0].after.id == 1
    store.undo(mine, batch)
    assert store.entries(mine, DAY) == []


def test_undo_conflict_leaves_the_whole_batch_untouched(store):
    _, mine = store.create_visitor("hi-IN")
    store.apply(mine, [add(), add("chai", 4000)], "r1")
    chai, auto = store.entries(mine, DAY)
    batch, _ = store.apply(mine, [edit(auto.id, amount_paise=13000), edit(auto.id, amount_paise=14000),
                                  edit(chai.id, amount_paise=5000)], "r2")
    store.apply(mine, [edit(auto.id, amount_paise=15000)], "r3")
    before_undo = store.entries(mine, DAY)
    with pytest.raises(UndoConflict):
        store.undo(mine, batch)
    assert store.entries(mine, DAY) == before_undo


def test_category_the_user_did_not_name_is_not_learned(store):
    _, mine = store.create_visitor("hi-IN")
    store.apply(mine, [add(category="Goa trip", by_user=True)], "r1")
    entry = store.entries(mine, DAY)[0]
    store.apply(mine, [edit(entry.id, amount_paise=1)], "r2")
    assert store.learned(mine) == {"auto": "Goa trip"}
    store.apply(mine, [edit(entry.id, category="fuel")], "r3")
    assert store.learned(mine) == {}


def test_learned_follows_the_latest_correction(store):
    _, mine = store.create_visitor("hi-IN")
    store.apply(mine, [add()], "r1")
    store.apply(mine, [add()], "r2")
    newer, older = store.entries(mine, DAY)
    store.apply(mine, [edit(newer.id, category="Office", by_user=True)], "r3")
    batch, _ = store.apply(mine, [edit(older.id, category="Goa trip", by_user=True)], "r4")
    assert store.learned(mine) == {"auto": "Goa trip"}
    store.undo(mine, batch)
    assert store.learned(mine) == {"auto": "Office"}


def test_concurrent_same_request_saves_once(store):
    _, mine = store.create_visitor("hi-IN")
    start = threading.Barrier(8)

    def save(_):
        start.wait()
        return store.apply(mine, [add()], "r1")

    with ThreadPoolExecutor(8) as pool:
        results = list(pool.map(save, range(8)))
    assert all(result == results[0] for result in results)
    assert len(store.entries(mine, DAY)) == 1


@pytest.mark.parametrize("category", ["Goa trip", "fuel"])
def test_echoed_category_keeps_the_users_choice(store, category):
    _, mine = store.create_visitor("hi-IN")
    store.apply(mine, [add(category=category, by_user=True)], "r1")
    chosen = store.entries(mine, DAY)[0]
    store.apply(mine, [edit(chosen.id, amount_paise=15000, category=category)], "r2")
    after = store.entries(mine, DAY)[0]
    assert (after.by_user, after.chosen) == (True, chosen.chosen)
    assert store.learned(mine) == {"auto": category}


def test_range_covers_both_ends_and_one_list_only(store):
    _, mine = store.create_visitor("hi-IN")
    _, other = store.create_visitor("hi-IN")
    days = [DAY.replace(day=d) for d in (1, 2, 5, 6)]
    store.apply(mine, [add(str(d.day), day=d) for d in days], "r1")
    store.apply(other, [add("theirs", day=days[1])], "r1")
    assert [e.item for e in store.entries_between(mine, days[1], days[2])] == ["5", "2"]
    store.apply(mine, [add(day=days[0]) for _ in range(600)], "r2")
    assert len(store.entries_between(mine, days[0], days[0])) == 601


def test_sending_an_undone_request_again_is_refused(store):
    _, mine = store.create_visitor("hi-IN")
    batch, _ = store.apply(mine, [add()], "r1")
    store.undo(mine, batch)
    with pytest.raises(Gone):
        store.batch(mine, "r1")
    with pytest.raises(Gone):
        store.apply(mine, [add()], "r1")
    assert store.entries(mine, DAY) == []


def test_a_full_limit_leaves_the_others_untouched(store):
    assert store.use_all([("mine", "1", 2), ("all", "", 1)], DAY)
    assert not store.use_all([("mine", "1", 2), ("all", "", 1)], DAY)
    assert store.use("mine", "1", DAY, 2)
    assert not store.use("mine", "1", DAY, 2)


def test_a_retry_is_free_only_after_a_failure_and_twice_at_most(store):
    limits = [("mine", "1", 1)]
    assert store.use_all(limits, DAY, "r1")
    assert not store.use_all(limits, DAY, "r1")
    for free in (True, True, False):
        store.allow_retry("r1", DAY)
        assert store.use_all(limits, DAY, "r1") is free
    assert not store.use_all(limits, DAY, "r2")


def test_the_daily_key_survives_a_late_request_for_yesterday(store):
    yesterday, tomorrow = DAY - timedelta(1), DAY + timedelta(1)
    old, today = store.daily_key(yesterday), store.daily_key(DAY)
    assert len(today) == 32 and old != today
    assert store.daily_key(yesterday) == old and store.daily_key(DAY) == today
    store.daily_key(tomorrow)
    assert store.daily_key(yesterday) != old


def rows(store, table):
    with store._db() as db:
        return db.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]


def test_old_batches_results_usage_and_audio_are_deleted(store):
    _, mine = store.create_visitor("hi-IN")
    today = today_india()
    store.use("rec", "a", today, 5)
    store.end_turn(mine, "r1", 0, {"kind": "saved"}, None, [add(by_user=True)])
    store.save_speech(mine, "a", b"mp3")
    store.save_summary(mine, "a", "text", b"mp3")
    batch = store.batch(mine, "r1")[0]
    store.daily_key(today + timedelta(2))
    assert [rows(store, t) for t in ("batches", "results", "usage", "spoken")] == [1, 1, 1, 2]
    store.daily_key(today + timedelta(3))
    assert [rows(store, t) for t in ("batches", "results", "usage", "spoken")] == [0, 0, 0, 0]
    assert len(store.entries(mine, DAY)) == 1
    with pytest.raises(Gone):
        store.undo(mine, batch)
    # A reused number would let an old undo button undo something new.
    assert store.apply(mine, [add()], "r2")[0] > batch


def test_a_turn_ended_twice_is_kept_once(store):
    _, mine = store.create_visitor("hi-IN")
    store.end_turn(mine, "r1", 0, {"kind": "saved"}, None, [add()])
    store.end_turn(mine, "r1", 0, {"kind": "ask"}, {"question": "?"}, [add()])
    assert store.result(mine, "r1") == {"kind": "saved"}
    assert len(store.entries(mine, DAY)) == 1 and store.get_talk(mine) is None


def test_a_failed_save_ends_nothing(store):
    _, mine = store.create_visitor("hi-IN")
    store.set_talk(mine, {"question": "?"})
    version = store.talk_version(mine)
    with pytest.raises(Gone):
        store.end_turn(mine, "r1", version, {"kind": "saved"}, None, [add(), edit(99, amount_paise=1)])
    assert store.entries(mine, DAY) == [] and store.result(mine, "r1") is None
    assert (store.get_talk(mine), store.talk_version(mine)) == ({"question": "?"}, version)


def test_kept_audio_is_private_and_matches_its_text(store):
    _, mine = store.create_visitor("hi-IN")
    _, other = store.create_visitor("hi-IN")
    store.save_summary(mine, "a", "text", b"one")
    store.save_speech(mine, "b", b"two")
    assert (store.saved_summary(mine, "a"), store.saved_speech(mine, "b")) == (("text", b"one"), b"two")
    assert store.saved_summary(mine, "x") is store.saved_speech(mine, "x") is None
    assert store.saved_summary(other, "a") is store.saved_speech(other, "b") is None
    store.save_speech(mine, "c", b"three")
    assert store.saved_speech(mine, "b") is None


def test_a_look_back_sees_result_and_batch_of_one_moment(store):
    mine = store.create_visitor("hi-IN")[1]
    stop = threading.Event()

    def look():
        seen = []
        while not stop.is_set():
            seen += [store.outcome(mine, f"r{n}") for n in range(20)]
        return seen

    with ThreadPoolExecutor(1) as pool:
        looking = pool.submit(look)
        for n in range(20):
            store.end_turn(mine, f"r{n}", n, {"kind": "saved"}, None, [add()])
        stop.set()
        assert all((result is None) == (batch is None) for result, batch in looking.result())
