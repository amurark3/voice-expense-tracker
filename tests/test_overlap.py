"""What happens when requests overlap, and how much one visitor can use."""
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta

import pytest

from app import guard
from app.rules import INDIA
from app.sarvam import SarvamUnavailable
from tests.calls import BlockedSarvam, code, join, record, usage, write
from tests.fakes import CHAI, FakeSarvam, ask, done, looking


def week(client):
    return client.get("/api/week").json()["data"]


def test_one_turn_at_a_time(make):
    sarvam = BlockedSarvam("listen", replies=[done(CHAI)])
    client = make(sarvam)
    join(client)
    with client, ThreadPoolExecutor(1) as pool:  # entering the client puts every request on one event loop
        first = pool.submit(record, client)
        sarvam.wait_for()
        assert code(record(client), 409) == code(write(client), 409) == "busy"
        assert usage(client, "recording") == 1
        sarvam.gate.set()
        assert first.result().json() == record(client).json()
    assert len(sarvam.listened) == 1 and len(week(client)["entries"]) == 1


def test_overlapping_answers_cannot_pass_the_question_limit(make):
    sarvam = BlockedSarvam("ask", replies=[ask(f"Kitna {n}?") for n in range(9)])
    client = make(sarvam)
    join(client)
    with client, ThreadPoolExecutor(5) as pool:
        waiting = [pool.submit(write, client, "hmm", f"r{n}") for n in range(5)]
        sarvam.wait_for()
        sarvam.gate.set()
        codes = [f.result().status_code for f in waiting]
    assert set(codes) <= {200, 409}
    kinds = [write(client, "hmm", f"s{n}").json()["data"]["kind"] for n in range(4 - codes.count(200))]
    assert kinds[-1] == "gave_up"


@pytest.mark.parametrize("kind", ["listen", "ask"])
def test_cancel_wins_over_a_recording_in_progress(make, kind):
    sarvam = BlockedSarvam(kind, replies=[done(CHAI)])
    client = make(sarvam)
    join(client)
    with client, ThreadPoolExecutor(1) as pool:
        first = pool.submit(record, client)
        sarvam.wait_for()
        assert client.delete("/api/talk").status_code == 200
        sarvam.gate.set()
        assert code(first.result(), 404) == "not_found"
    assert week(client)["entries"] == [] and week(client)["question"] is None


def test_slow_sarvam_leaves_room_for_everything_else(make):
    sarvam = BlockedSarvam("listen", replies=[done(CHAI)] * 20)
    client = make(sarvam)
    visitors = []
    for _ in range(21):
        visitors.append({"Cookie": join(client).headers["set-cookie"].split(";")[0]})
        client.cookies.clear()

    def speak(visitor):
        return client.post("/api/recordings", files={"audio": ("a", b"sound", "audio/webm")},
                           data={"request_id": "r1"}, headers=visitor)

    with client, ThreadPoolExecutor(20) as pool:
        waiting = [pool.submit(speak, visitor) for visitor in visitors[:20]]
        sarvam.wait_for(20)
        assert code(speak(visitors[20]), 503) == "unavailable"
        assert usage(client, "recording") == 20
        assert client.get("/api/week", headers=visitors[20]).json()["data"]["language"] == "hi-IN"
        by_hand = {"item": "x", "amount": 1, "request_id": "a"}
        assert client.post("/api/entries", json=by_hand, headers=visitors[20]).status_code == 200
        sarvam.gate.set()
        assert {f.result().status_code for f in waiting} == {200}


def test_sarvam_calls_have_a_hard_daily_ceiling(make):
    sarvam = FakeSarvam(replies=[done(CHAI)])
    client = make(sarvam, sarvam_calls_per_day=2)
    join(client)
    record(client)
    assert code(record(client, "r2"), 429) == "limit"
    assert (len(sarvam.listened), len(sarvam.asked)) == (1, 1)
    assert client.patch("/api/entries/1", json={"amount": 5, "request_id": "m"}).status_code == 200
    assert week(client)["total"] == 5
    assert client.post("/api/summary").status_code == 200
    assert code(client.post("/api/summary/audio"), 429) == "limit"


def test_parallel_requests_cannot_pass_a_limit(make):
    client = make(network_per_day=3, new_visitors_per_day=100)

    def new_visitor(_):
        return client.app.state.store.use("k", "", datetime.now(INDIA).date(), 3)

    with ThreadPoolExecutor(8) as pool:
        assert sum(pool.map(new_visitor, range(20))) == 3


def test_new_visitors_have_an_overall_limit(make):
    client = make(new_visitors_per_day=1)
    join(client)
    client.cookies.clear()
    assert code(client.put("/api/settings", json={"language": "hi-IN"}), 429) == "limit"


def test_the_five_minutes_end_when_the_reply_arrives(make, monkeypatch):
    clock = [datetime.now(INDIA)]
    monkeypatch.setattr(guard, "arrival", lambda: clock[0])

    class Slow(FakeSarvam):
        def listen(self, *args):
            clock[0] += timedelta(seconds=5)
            return super().listen(*args)

    sarvam = Slow(replies=[ask("Kitna?"), done(CHAI)])
    client = make(sarvam)
    join(client)
    write(client, "petrol")
    clock[0] += timedelta(minutes=4, seconds=58)
    sarvam.asked.clear()
    record(client)
    assert "petrol" in str(sarvam.asked[0][1:])


@pytest.mark.parametrize("length,status", [(400, 200), (401, 413)])
def test_a_long_question_is_not_spoken(make, length, status):
    sarvam = FakeSarvam()
    client = make(sarvam)
    join(client)
    # Stored directly, because interpret() already refuses questions this long.
    client.app.state.store.set_talk(1, {"question": "a" * length, "at": datetime.now(INDIA).isoformat()})
    speech = client.post("/api/speech")
    assert speech.status_code == status and len(sarvam.spoken) == (status == 200)
    if status == 413:
        assert code(speech, 413) == "too_large" and usage(client, "speech") == 0


def test_replaying_costs_nothing_until_the_language_changes(make):
    sarvam = FakeSarvam(replies=[ask("Kitna?")])
    client = make(sarvam, recordings_per_day=2)
    join(client)
    write(client, "petrol")
    assert [client.post("/api/speech").content for _ in range(3)] == [b"mp3"] * 3
    assert len(sarvam.spoken) == 1
    join(client, "ta-IN")
    client.post("/api/speech")
    assert [language for _, language in sarvam.spoken] == ["hi-IN", "ta-IN"]


def test_conversations_and_audio_are_private(make):
    today = datetime.now(INDIA).date().isoformat()
    mine = make(FakeSarvam(replies=[done(CHAI, lookup=looking(today, today)), ask("Kitna?")]))
    join(mine)
    write(mine)
    mine.post("/api/summary"), mine.post("/api/summary/audio")
    write(mine, "petrol", "t2")
    theirs = make()
    join(theirs)
    assert week(theirs)["question"] is None and week(theirs)["customs"] == []
    assert code(theirs.post("/api/speech"), 404) == "not_found"
    assert theirs.post("/api/summary").json()["data"] is None
    assert code(theirs.post("/api/summary/audio"), 404) == "not_found"
    theirs.delete("/api/talk")
    assert week(mine)["question"] == "Kitna?"


def test_a_failed_turn_can_be_sent_again(make):
    sarvam = FakeSarvam(replies=[SarvamUnavailable("slow"), SarvamUnavailable("slow"), done(CHAI)])
    client = make(sarvam, recordings_per_day=1)
    join(client)
    assert record(client).status_code == 503
    assert record(client).json()["data"]["kind"] == "saved"
