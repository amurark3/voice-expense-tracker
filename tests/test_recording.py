from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta

import pytest

from app import recording, talks
from app.interpret import NotUnderstood
from app.recording import handle, open_question, repeated, speakable
from app.rules import INDIA, Action
from app.sarvam import SarvamUnavailable
from app.store import Gone, Store
from tests.fakes import CHAI, FakeSarvam, ask, done, looking

NOW = datetime(2026, 12, 25, 20, 0, tzinfo=INDIA)
DAY = NOW.date()
TODAY = looking(DAY.isoformat(), DAY.isoformat())


@pytest.fixture
def store(tmp_path):
    return Store(str(tmp_path / "t.db"))


@pytest.fixture
def mine(store):
    return store.create_visitor("hi-IN")[1]


@pytest.fixture
def say(store, mine):
    def run(sarvam, text, request="r1", now=NOW):
        return handle(store, sarvam, mine, text, "hi-IN", request, now)
    return run


def test_question_then_answer(store, mine, say):
    autos = [Action("add", None, "auto", p, "local_travel", d) for p, d in
             ((9000, DAY - timedelta(1)), (12000, DAY))]
    store.apply(mine, autos, "seed")
    old = store.entries(mine, DAY - timedelta(1))[-1]
    sarvam = FakeSarvam(replies=[ask("Aaj wala ya kal wala?"), done(dict(type="delete", entry_id=old.id))])
    first = say(sarvam, "auto hata do", "r1")
    assert (first.kind, first.question) == ("ask", "Aaj wala ya kal wala?")
    assert open_question(store, mine, NOW) == speakable(store, mine, NOW) == "Aaj wala ya kal wala?"
    assert len(store.entries(mine, old.day)) == 2
    sarvam.asked.clear()
    second = say(sarvam, "kal wala auto", "r2")
    assert second.kind == "saved"
    assert [e.day for e in store.entries(mine, old.day)] == [DAY]
    assert sarvam.asked[0][1:] == [{"role": "user", "content": "auto hata do"},
                                   {"role": "assistant", "content": "Aaj wala ya kal wala?"},
                                   {"role": "user", "content": "kal wala auto"}]
    assert speakable(store, mine, NOW) is None


def test_gives_up_after_three_questions(store, mine, say):
    sarvam = FakeSarvam(replies=[ask(f"Kitna {n}?") for n in "abcd"] + [done(CHAI)])
    kinds = [say(sarvam, "hmm", f"r{n}").kind for n in range(4)]
    assert kinds == ["ask", "ask", "ask", "gave_up"]
    assert open_question(store, mine, NOW) is None
    sarvam.asked.clear()
    assert say(sarvam, "hmm", "r3").kind == "gave_up" and sarvam.asked == []
    say(sarvam, "chai 40", "r4")
    assert "hmm" not in str(sarvam.asked[0][1:])


@pytest.mark.parametrize("minutes,kept", [(4, True), (5, False)])
def test_old_question_expires(store, mine, say, minutes, kept):
    sarvam = FakeSarvam(replies=[ask("Kitna?"), done(CHAI)])
    say(sarvam, "petrol", "r1")
    later = NOW + timedelta(minutes=minutes)
    assert open_question(store, mine, later) == ("Kitna?" if kept else None)
    sarvam.asked.clear()
    say(sarvam, "chai 40", "r2", later)
    assert ("petrol" in str(sarvam.asked[0][1:])) is kept


def test_each_question_restarts_the_five_minutes(store, mine, say):
    sarvam = FakeSarvam(replies=[ask("Kitna?"), ask("Kya?")])
    say(sarvam, "petrol", "r1")
    say(sarvam, "hmm", "r2", NOW + timedelta(minutes=4))
    assert open_question(store, mine, NOW + timedelta(minutes=8)) == "Kya?"


def test_retry_repeats_the_same_result(store, mine, say):
    sarvam = FakeSarvam(replies=[ask("Kitna?"), done(CHAI)])
    for text, request, kind in (("chai", "r1", "ask"), ("chai 40", "r2", "saved")):
        first = say(sarvam, text, request)
        assert (first.kind, first.transcript) == (kind, text)
        sarvam.asked.clear()
        assert say(sarvam, text, request) == first
        assert sarvam.asked == []
    assert len(store.entries(mine, DAY)) == 1


def test_an_older_save_is_still_recognised(store, mine, say):
    sarvam = FakeSarvam(replies=[done(CHAI), done(CHAI)])
    first = say(sarvam, "chai 40", "r1")
    say(sarvam, "chai 40", "r2")
    again = say(sarvam, "chai 40", "r1")
    assert (again.kind, again.batch_id, again.changes) == ("saved", first.batch_id, first.changes)
    assert len(store.entries(mine, DAY)) == 2


def test_older_questions_and_answers_are_recognised(store, mine, say):
    sarvam = FakeSarvam(replies=[ask("Kitna?"), done(CHAI), done(lookup=TODAY)])
    results = [say(sarvam, text, f"r{n}") for n, text in enumerate(("petrol", "chai 40", "aaj kitna hua"))]
    sarvam.asked.clear()
    assert [say(sarvam, "x", f"r{n}") for n in range(3)] == results
    assert sarvam.asked == [] and open_question(store, mine, NOW) is None


def test_a_cancelled_question_stays_closed_when_sent_again(store, mine, say):
    sarvam = FakeSarvam(replies=[ask("Kitna?")])
    first = say(sarvam, "petrol")
    store.clear_talk(mine)
    assert say(sarvam, "petrol") == first
    assert open_question(store, mine, NOW) is None


@pytest.mark.parametrize("reply", [ask("Kitna?"), done(CHAI), done(lookup=TODAY)])
def test_cancelling_stops_the_turn_in_progress(store, mine, say, reply):
    class Cancelled(FakeSarvam):
        def ask(self, *args):
            store.clear_talk(mine)
            return super().ask(*args)

    for _ in range(2):  # sending it again must not bring it back either
        with pytest.raises(Gone):
            say(Cancelled(replies=[reply]), "chai 40")
    assert speakable(store, mine, NOW) is None and store.entries(mine, DAY) == []


@pytest.mark.parametrize("change", ["undo", "edit"])
def test_an_outdated_answer_is_not_spoken(store, mine, say, change):
    batch = say(FakeSarvam(replies=[done(CHAI, lookup=TODAY)]), "chai 40, aaj kitna hua").batch_id
    assert speakable(store, mine, NOW)
    if change == "undo":
        store.undo(mine, batch)
    else:
        store.apply(mine, [Action("change", 1, None, 5000, None, None)], "m1")
    assert speakable(store, mine, NOW) is None


@pytest.mark.parametrize("change", ["edit", "undo"])
@pytest.mark.parametrize("actions", [(), (CHAI,)])
def test_an_answer_outdated_while_it_was_worked_out_is_not_spoken(store, mine, say, monkeypatch, actions, change):
    batch, _ = store.apply(mine, [Action("add", None, "auto", 9000, "local_travel", DAY)], "seed")
    work_out = recording.answer

    def slow(*args):
        text = work_out(*args)
        if change == "undo":
            store.undo(mine, batch)
        else:
            store.apply(mine, [Action("change", 1, None, 5000, None, None)], "m1")
        return text

    monkeypatch.setattr(recording, "answer", slow)
    result = say(FakeSarvam(replies=[done(*actions, lookup=TODAY)]), "chai 40, aaj kitna hua")
    assert result.kind == ("saved" if actions else "answered")
    assert speakable(store, mine, NOW) is None


def test_a_lookup_answers_and_saves_nothing(store, mine, say):
    sarvam = FakeSarvam(replies=[done(CHAI), done(lookup=TODAY)])
    say(sarvam, "chai 40", "r1")
    result = say(sarvam, "aaj kitna hua", "r2")
    assert (result.kind, result.batch_id, result.changes) == ("answered", None, ())
    assert "40" in result.answer and speakable(store, mine, NOW) == result.answer
    sarvam.asked.clear()
    assert say(sarvam, "aaj kitna hua", "r2") == result
    assert sarvam.asked == [] and len(store.entries(mine, DAY)) == 1


def test_saves_first_then_answers(store, mine, say):
    sarvam = FakeSarvam(replies=[done(CHAI, lookup=TODAY)])
    result = say(sarvam, "chai 40, aaj kitna hua")
    assert result.kind == "saved" and len(result.changes) == 1
    assert "40" in result.answer
    assert say(sarvam, "chai 40, aaj kitna hua") == result


def test_a_crash_while_answering_does_not_lose_or_repeat_the_save(store, mine, say, monkeypatch):
    def broken(*_):
        raise RuntimeError
    monkeypatch.setattr(recording, "answer", broken)
    sarvam = FakeSarvam(replies=[ask("Kitna?"), done(CHAI, lookup=TODAY)])
    say(sarvam, "chai", "r0")
    with pytest.raises(RuntimeError):
        say(sarvam, "chai 40, aaj kitna hua")
    assert open_question(store, mine, NOW) is None
    again = say(sarvam, "chai 40, aaj kitna hua")
    assert (again.kind, again.transcript) == ("saved", "chai 40, aaj kitna hua")
    assert len(store.entries(mine, DAY)) == 1


@pytest.mark.parametrize("sarvam,error", [
    (FakeSarvam(fail=True), SarvamUnavailable), (FakeSarvam(replies=["bad", "bad"]), NotUnderstood)])
def test_a_failure_keeps_the_open_question(store, mine, say, sarvam, error):
    say(FakeSarvam(replies=[ask("Kitna?")]), "petrol", "r1")
    with pytest.raises(error):
        say(sarvam, "200", "r2")
    assert open_question(store, mine, NOW) == "Kitna?"
    assert store.entries(mine, DAY) == []


def test_an_undone_recording_is_not_reported_as_saved(store, mine, say):
    sarvam = FakeSarvam(replies=[done(CHAI)])
    store.undo(mine, say(sarvam, "chai 40").batch_id)
    with pytest.raises(Gone):
        say(sarvam, "chai 40")
    assert store.entries(mine, DAY) == []


def test_only_recent_entries_are_offered(store, mine, say):
    adds = [Action("add", None, f"item{n}", 100, "other", DAY) for n in range(51)]
    old = [Action("add", None, "purana", 100, "other", DAY - timedelta(15))]
    store.apply(mine, adds, "seed")
    sarvam = FakeSarvam(replies=[done(CHAI), done(CHAI)])
    say(sarvam, "chai 40", "r1")
    listed = sarvam.asked[0][0]["content"]
    assert "item50" in listed and '"item0"' not in listed
    other = store.create_visitor("hi-IN")[1]
    store.apply(other, old, "seed")
    sarvam.asked.clear()
    handle(store, sarvam, other, "chai 40", "hi-IN", "r1", NOW)
    assert "purana" not in sarvam.asked[0][0]["content"]


@pytest.mark.parametrize("moment", ["before", "after"])
def test_a_turn_ending_while_it_is_looked_up_is_never_half_seen(store, mine, monkeypatch, moment):
    read, ended = talks._result, []

    def end_turn():
        if not ended:
            ended.append(True)
            store.end_turn(mine, "r1", 0, {"kind": "saved", "transcript": "chai"}, None,
                           [Action("add", None, "chai", 4000, "other", DAY)])

    def racing(*args):
        if moment == "before":
            end_turn()
        found = read(*args)
        end_turn()
        return found

    monkeypatch.setattr(talks, "_result", racing)
    seen = repeated(store, mine, "r1")
    assert seen is None or (seen.batch_id, len(seen.changes), seen.transcript) == (1, 1, "chai")


def test_the_same_request_twice_at_once_saves_once(store, mine, say):
    sarvam = FakeSarvam(replies=[done(CHAI)] * 2)
    with ThreadPoolExecutor(2) as pool:
        results = list(pool.map(lambda _: say(sarvam, "chai 40"), range(2)))
    assert results[0] == results[1] and results[0].kind == "saved"
    assert len(store.entries(mine, DAY)) == 1
