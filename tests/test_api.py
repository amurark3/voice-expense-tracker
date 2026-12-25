import json
import sqlite3
import threading
import time
from concurrent.futures import ThreadPoolExecutor

import pytest

from app.rules import today_india
from tests.calls import code, join, record, write
from tests.fakes import CHAI, FakeSarvam, ask, done, looking


def test_language_first_then_change(make):
    client = make()
    assert client.get("/api/week").json()["data"]["language"] is None
    assert record(client).status_code == 401
    cookie = join(client).headers["set-cookie"].lower()
    assert all(part in cookie for part in ("httponly", "samesite=lax", "secure"))
    join(client, "ta-IN")
    assert client.get("/api/week").json()["data"]["language"] == "ta-IN"
    assert client.put("/api/settings", json={"language": "fr-FR"}).status_code == 422


def test_record_edit_undo(make):
    sarvam = FakeSarvam(replies=[done(CHAI)])
    client = make(sarvam)
    join(client)
    data = record(client).json()["data"]
    assert (data["kind"], data["transcript"]) == ("saved", "chai 40")
    assert record(client).json()["data"]["kind"] == "saved"
    assert len(sarvam.listened) == 1
    entry = data["changes"][0]["after"]
    assert entry["amount"] == 40
    edited = client.patch(f"/api/entries/{entry['id']}", json={"amount": 50, "request_id": "m1"})
    assert edited.json()["data"]["changes"][0]["after"]["amount"] == 50
    assert client.post(f"/api/batches/{data['batch_id']}/undo").status_code == 409
    week = client.get("/api/week").json()["data"]
    assert week["total"] == 50 and week["categories"] == [{"category": "chai_snacks", "amount": 50}]
    assert client.delete(f"/api/entries/{entry['id']}?request_id=m2").status_code == 200
    assert client.get("/api/week").json()["data"]["entries"] == []


def test_manual_category_is_remembered(make):
    client = make(FakeSarvam(replies=[done(CHAI)]))
    join(client)
    entry = record(client).json()["data"]["changes"][0]["after"]
    client.patch(f"/api/entries/{entry['id']}", json={"category": "Office", "request_id": "m"})
    assert client.get("/api/week").json()["data"]["customs"] == ["Office"]


def test_silence_saves_nothing(make):
    sarvam = FakeSarvam(heard="")
    client = make(sarvam)
    join(client)
    response = record(client)
    assert (response.status_code, response.json()["error"]["code"]) == (422, "not_heard")
    assert sarvam.asked == []


def test_sarvam_down_keeps_entries_editable(make):
    sarvam = FakeSarvam(replies=[done(CHAI)])
    client = make(sarvam)
    join(client)
    entry = record(client).json()["data"]["changes"][0]["after"]
    sarvam.fail = True
    down = record(client, "r2")
    assert (down.status_code, down.json()["error"]["code"]) == (503, "unavailable")
    assert client.patch(f"/api/entries/{entry['id']}", json={"amount": 5, "request_id": "m"}).status_code == 200


def test_visitors_are_separate(make):
    a = make(FakeSarvam(replies=[done(CHAI)]))
    join(a)
    data = record(a).json()["data"]
    b = make()
    join(b)
    entry_id = data["changes"][0]["after"]["id"]
    assert b.get("/api/week").json()["data"]["entries"] == []
    assert b.patch(f"/api/entries/{entry_id}", json={"amount": 1, "request_id": "x"}).status_code == 404
    assert b.delete(f"/api/entries/{entry_id}?request_id=y").status_code == 404
    assert b.post(f"/api/batches/{data['batch_id']}/undo").status_code == 404


def test_typed_question_and_speech(make):
    sarvam = FakeSarvam(replies=[ask("Kitna?")])
    client = make(sarvam)
    join(client)
    assert client.post("/api/speech").status_code == 404
    typed = client.post("/api/sentences", json={"text": "petrol", "request_id": "t"})
    assert typed.json()["data"]["question"] == "Kitna?"
    speech = client.post("/api/speech")
    assert (speech.content, sarvam.spoken) == (b"mp3", [("Kitna?", "hi-IN")])
    client.delete("/api/talk")
    assert client.post("/api/speech").status_code == 404


def test_summary_is_reused_until_entries_change(make):
    sarvam = FakeSarvam(replies=[done(CHAI)])
    client = make(sarvam, summaries_per_day=2)
    join(client)
    assert client.post("/api/summary").json()["data"] is None
    entry = record(client).json()["data"]["changes"][0]["after"]
    first = client.post("/api/summary").json()["data"]
    assert client.post("/api/summary").json()["data"] == first
    assert len(sarvam.spoken) == 1
    client.patch(f"/api/entries/{entry['id']}", json={"amount": 70, "request_id": "m"})
    assert "70" in client.post("/api/summary").json()["data"]["text"]
    client.patch(f"/api/entries/{entry['id']}", json={"amount": 80, "request_id": "n"})
    assert client.post("/api/summary").status_code == 429


def test_summary_without_a_voice_is_shown_but_not_kept(make):
    sarvam = FakeSarvam(replies=[done(CHAI)])
    client = make(sarvam)
    join(client)
    record(client)
    sarvam.fail = True
    silent = client.post("/api/summary").json()["data"]
    assert "40" in silent["text"] and silent["audio"] is None
    sarvam.fail = False
    assert client.post("/api/summary").json()["data"] == {**silent, "audio": "bXAz"}


TODAY = looking(today_india().isoformat(), today_india().isoformat())


def test_reply_shapes(make):
    client = make(FakeSarvam(replies=[done(dict(CHAI, amount=40.5), lookup=TODAY)], heard="chai 40.5"))
    today = today_india().isoformat()
    assert client.get("/api/week").json() == {"success": True, "error": None, "data": {
        "language": None, "today": today, "total": 0, "categories": [], "entries": [], "customs": [],
        "question": None}}
    join(client)
    body = record(client).json()
    data = body["data"]
    entry = {"id": 1, "item": "chai", "amount": 40.5, "category": "chai_snacks", "date": today}
    assert "40.50" in data["answer"]
    assert body == {"success": True, "error": None, "data": {
        "kind": "saved", "transcript": "chai 40.5", "question": None, "answer": data["answer"],
        "batch_id": 1, "changes": [{"before": None, "after": entry}]}}
    assert record(client).json() == body
    assert client.get("/api/week").json()["data"]["entries"] == [entry]


def test_answer_is_spoken_and_not_worked_out_again(make):
    sarvam = FakeSarvam(replies=[done(lookup=TODAY)])
    client = make(sarvam)
    join(client)
    first = record(client).json()["data"]
    assert first["kind"] == "answered"
    sarvam.asked.clear()
    assert record(client).json()["data"] == first
    assert len(sarvam.listened) == 1 and sarvam.asked == []
    speech = client.post("/api/speech", json={"text": "something else"})
    assert speech.headers["content-type"] == "audio/mpeg"
    assert sarvam.spoken == [(first["answer"], "hi-IN")]


def test_week_shows_the_open_question_and_sorts_categories(make):
    rent = dict(type="add", item="kiraya", amount=900, category="rent_society")
    old = dict(type="add", item="petrol", amount=300, category="fuel", date="2020-01-01")
    client = make(FakeSarvam(replies=[done(CHAI, rent, old), ask("Kitna?")]))
    join(client)
    write(client, "chai 40, kiraya 900, petrol 300")
    write(client, "petrol", "t2")
    week = client.get("/api/week").json()["data"]
    assert week["question"] == "Kitna?" and week["total"] == 940
    assert [c["category"] for c in week["categories"]] == ["rent_society", "chai_snacks"]
    assert {e["item"] for e in week["entries"]} == {"chai", "kiraya"}


def test_undone_recording_sent_again_is_not_found(make):
    client = make(FakeSarvam(replies=[done(CHAI)]))
    join(client)
    batch = record(client).json()["data"]["batch_id"]
    assert client.post(f"/api/batches/{batch}/undo").json()["success"]
    assert code(record(client), 404) == "not_found"
    assert client.get("/api/week").json()["data"]["entries"] == []


def test_manual_edits_repeat_and_undo_like_recordings(make):
    client = make(FakeSarvam(replies=[done(CHAI)]))
    join(client)
    record(client)
    bodies = [client.patch("/api/entries/1", json={"amount": 50, "request_id": "m"}).json() for _ in range(2)]
    assert bodies[0] == bodies[1]
    client.post(f"/api/batches/{bodies[0]['data']['batch_id']}/undo")
    assert client.get("/api/week").json()["data"]["total"] == 40
    gone = client.delete("/api/entries/1?request_id=d").json()["data"]
    assert gone["changes"][0]["after"] is None
    client.post(f"/api/batches/{gone['batch_id']}/undo")
    assert client.get("/api/week").json()["data"]["total"] == 40


@pytest.mark.parametrize("change", [
    {}, {"amount": 0}, {"amount": 1_000_001}, {"amount": True}, {"amount": "5"}, {"date": "2999-01-01"},
    {"date": "secret-date"}, {"item": "  ", "amount": 5}, {"item": "\ud800"}])
def test_bad_edits_are_refused_without_echo(make, change):
    client = make(FakeSarvam(replies=[done(CHAI)]))
    join(client)
    record(client)
    content = json.dumps({**change, "request_id": "m"})
    response = client.patch("/api/entries/1", content=content, headers={"Content-Type": "application/json"})
    assert code(response, 422) == "invalid"
    assert response.json()["error"] == {"code": "invalid"}
    assert client.get("/api/week").json()["data"]["total"] == 40


def tries(path):
    with sqlite3.connect(path) as db:
        return db.execute("SELECT count FROM usage WHERE kind='request'").fetchone()[0]


def test_the_same_request_twice_at_once_is_one_entry(make, tmp_path):
    class Slow(FakeSarvam):
        def listen(self, *args):
            started.set()
            assert release.wait(5), "the server stopped answering"
            return super().listen(*args)

    started, release = threading.Event(), threading.Event()
    sarvam = Slow(replies=[done(CHAI)])
    client = make(sarvam, recordings_per_day=1)
    join(client)
    with client, ThreadPoolExecutor(2) as pool:  # entering the client puts every request on one event loop
        first = pool.submit(record, client)
        assert started.wait(5)
        second = pool.submit(record, client)
        # The server keeps answering while a recording waits for Sarvam.
        assert client.get("/api/week").status_code == 200
        while tries(tmp_path / "t.db") < 2 and not second.done():
            time.sleep(0.01)
        time.sleep(0.1)  # time for the second one to reach Sarvam, if nothing held it back
        release.set()
        assert first.result().json() == second.result().json()
    assert len(sarvam.listened) == 1
    assert len(client.get("/api/week").json()["data"]["entries"]) == 1


def test_noise_without_words_is_not_heard(make):
    sarvam = FakeSarvam(heard=" ... ")
    client = make(sarvam)
    join(client)
    assert code(record(client), 422) == "not_heard" and sarvam.asked == []
