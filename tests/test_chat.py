"""The book keeps just one copy of a turn, even after Undo and retry data expire."""
from datetime import timedelta

import pytest

from app.history import prune
from app.rules import today_india
from app.store import Gone
from tests.calls import code, join, record, usage, write
from tests.fakes import CHAI, FakeSarvam, ask, done, looking, off_topic, wish
from tests.test_store import add, edit, rows


def page(client, before=None):
    path = "/api/chat" + (f"?before={before}" if before else "")
    response = client.get(path)
    assert response.status_code == 200
    return response.json()["data"]


def test_mic_and_text_share_private_free_history(make):
    fake = FakeSarvam(replies=[done(CHAI), ask("How much?"), off_topic()])
    client, other = make(fake, recordings_per_day=3), make()
    assert code(client.get("/api/chat"), 401) == "no_visitor"
    join(client, "en-IN")
    join(other)
    record(client, audio=b"private recording")
    record(client)
    write(client, "bus")
    refusal = write(client, "a joke", "j").json()["data"]
    fake.fail = True
    before = usage(client, "recording")
    history = page(client)
    assert page(other)["turns"] == []
    other.delete("/api/chat")
    assert page(client) == history and usage(client, "recording") == before
    assert "private recording" not in str(history)
    last, question, first = history["turns"]
    assert last["answer"] == refusal["answer"] and last["kind"] == "off_topic"
    assert question["question"] == history["question"] == "How much?"
    assert first["transcript"] == "chai 40" and first["status"] == "undo"
    assert first["changes"][0]["after"]["amount"] == 40


def test_delete_leaves_book_and_invalidates_pending_turns(make, store):
    client = make(FakeSarvam(replies=[done(CHAI), ask("How much?")]))
    join(client)
    write(client)
    write(client, "bus", "ask")
    mine = store.visitor(client.cookies["expenses"]).list_id
    version = store.talk_version(mine)
    assert client.delete("/api/chat").status_code == 200
    assert not store.get_talk(mine) and not store.last_answer(mine)
    assert store.result(mine, "ask") == {"kind": "cancelled"}
    store.end_turn(mine, "late", version, {"kind": "saved"}, None, [add()])
    assert write(client).status_code == 404
    assert page(client)["turns"] == []
    assert len(client.get("/api/week").json()["data"]["entries"]) == 1


def test_cursor_does_not_shift_and_dates_and_count_are_bounded(make, store):
    client = make()
    join(client)
    mine = store.visitor(client.cookies["expenses"]).list_id

    def append(n):
        store.end_turn(mine, str(n), n, {"kind": "answered", "transcript": str(n)}, None, [])

    for n in range(501):
        append(n)
    first = page(client)
    assert len(first["turns"]) == 30
    with store._db(write=True) as db:
        prune(db, today_india())
    assert rows(store, "chat_turns") == 500
    append(501)
    second = page(client, first["next"])
    assert [t["transcript"] for t in second["turns"]] == list(map(str, range(470, 440, -1)))
    assert client.get("/api/chat?before=-1").status_code == 422
    with store._db(write=True) as db:
        db.execute("UPDATE chat_turns SET day=?", ((today_india() - timedelta(days=90)).isoformat(),))
    assert not page(client)["turns"]
    store.daily_key(today_india() + timedelta(days=1))
    assert rows(store, "chat_turns") == 0


def test_history_is_in_the_turn_transaction(store, monkeypatch):
    mine = store.create_visitor("en-IN")[1]
    with pytest.raises(Gone):
        store.end_turn(mine, "bad", 0, {"kind": "saved"}, None, [add(), edit(888, amount_paise=1)])
    assert rows(store, "chat_turns") == 0

    def fail(*args):
        raise RuntimeError("simulated history failure")

    monkeypatch.setattr("app.talks.remember", fail)
    with pytest.raises(RuntimeError):
        store.end_turn(mine, "bad", 0, {"kind": "saved"}, None, [add()])
    assert rows(store, "entries") == rows(store, "results") == 0


def test_cards_outlive_their_batches_and_retries_cannot_buy_again(make, store):
    fake = FakeSarvam(replies=[done(CHAI)] * 3)
    client = make(fake)
    join(client)
    for n in range(3):
        write(client, request=str(n))
    third, second, first = page(client)["turns"]
    client.post(f"/api/batches/{first['batch_id']}/undo")
    ident = second["changes"][0]["after"]["id"]
    client.patch(f"/api/entries/{ident}", json={"amount": 50, "request_id": "edit"})
    assert [t["status"] for t in page(client)["turns"]] == ["undo", "changed", "undone"]
    store.daily_key(today_india() + timedelta(days=3))
    assert rows(store, "results") == rows(store, "batches") == 0
    assert [t["status"] for t in page(client)["turns"]] == ["expired", "changed", "undone"]
    assert write(client, request="2").status_code == 404
    assert len(fake.asked) == 3 and rows(store, "entries") == 2


def test_mixed_answer_uses_just_saved_numbers_and_preserves_them(make):
    day = today_india().isoformat()
    client = make(FakeSarvam(replies=[done(CHAI, lookup=looking(day, day, category="chai_snacks"))]))
    join(client, "en-IN")
    result = write(client, "chai 40, how much on snacks today?").json()["data"]
    [turn] = page(client)["turns"]
    assert turn["answer"] == result["answer"]
    assert turn["spent"] == dict(start=day, end=day, category="chai_snacks", item=None, total=40, count=1)
    client.post(f"/api/batches/{turn['batch_id']}/undo")
    assert page(client)["turns"][0]["spent"] == turn["spent"]


def test_purchase_numbers_are_a_snapshot(make):
    client = make(FakeSarvam(replies=[wish("afford", price=300, item="shoes")]))
    join(client, "en-IN")
    client.put("/api/goal", json=dict(saving=3000, money=60000, request_id="g"))
    write(client, "Can I spend 300 on shoes?")
    [turn] = page(client)["turns"]
    assert turn["purchase"]["price"] == 300
    assert turn["purchase"]["now"]["today"] - turn["purchase"]["after"]["today"] == 300
    client.delete("/api/goal?request_id=d")
    assert page(client)["turns"] == [turn]


def test_long_transcript_is_capped_and_goal_can_be_undone(make):
    fake = FakeSarvam(heard="chai 40 " + "x" * 3000, replies=[done(CHAI), wish("set", saving=2000, money=9000)])
    client = make(fake)
    join(client, "en-IN")
    record(client)
    write(client, "I have 9000, save 2000 this month")
    goal, tea = page(client)["turns"]
    assert len(tea["transcript"]) <= 1000
    assert goal["goal"]["after"]["saving"] == 2000 and goal["status"] == "undo"
    client.post(f"/api/batches/{goal['batch_id']}/undo")
    assert page(client)["turns"][0]["status"] == "undone"


def test_late_answer_cannot_restore_cleared_text(store):
    mine = store.create_visitor("en-IN")[1]
    store.end_turn(mine, "a", 0, {"kind": "saved", "transcript": "private"}, None, [add()])
    store.erase_history(mine)
    store.add_answer(mine, "a", 1, "late", store.edits(mine))
    assert rows(store, "chat_turns") == 0
    assert store.result(mine, "a") == {"kind": "cancelled"} and not store.last_answer(mine)
    assert rows(store, "entries") == 1


def test_oldest_day_goal_change_and_a_cancelled_question(make, store):
    client = make(FakeSarvam(replies=[wish("set", saving=2000, money=9000), ask("How much?")]))
    join(client, "en-IN")
    mine = store.visitor(client.cookies["expenses"]).list_id
    store.end_turn(mine, "old", 0, {"kind": "answered", "answer": "x" * 2000}, None, [],
                   day=today_india() - timedelta(days=89))
    write(client, "I have 9000, save 2000 this month")
    client.put("/api/goal", json=dict(saving=1000, request_id="g"))
    write(client, "bus", "bus")
    assert page(client)["question"] == "How much?"
    client.delete("/api/talk")
    data = page(client)
    assert not data["question"]
    question, goal, old = data["turns"]
    assert question["question"] == "How much?" and goal["status"] == "changed"
    assert len(old["answer"]) == 1000


def test_history_keeps_both_sides_and_the_day_of_a_correction(make, store):
    client = make()
    join(client)
    mine = store.visitor(client.cookies["expenses"]).list_id
    store.end_turn(mine, "add", 0, {"kind": "saved"}, None, [add()])
    original = page(client)["turns"][0]["changes"][0]["after"]
    change = edit(original["id"], amount_paise=8900, day=today_india(), item="new")
    store.end_turn(mine, "edit", 1, {"kind": "saved"}, None, [change])
    correction, first = page(client)["turns"]
    assert first["status"] == "changed" and correction["status"] == "undo"
    [card] = correction["changes"]
    assert card["before"] == original and card["after"] == {
        **original, "amount": 89, "date": today_india().isoformat(), "item": "new"}
