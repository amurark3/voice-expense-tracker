"""An unsupported classification must never be enough to refuse or save."""
import json
from datetime import datetime, timedelta

import pytest

from app.i18n import LANGUAGES, strings
from app.instructions import SCHEMA
from app.interpret import NotUnderstood
from app.recording import handle, open_question, speakable
from app.rules import INDIA
from app.sarvam import SarvamUnavailable
from tests.calls import join
from tests.fakes import CHAI, FakeSarvam, ask, done, looking, off_topic, same
from tests.test_interpret import AUTO, run

NOW = datetime(2026, 12, 25, 20, 0, tzinfo=INDIA)
FIXED = strings("hi-IN")["convo_guide"]
MINE = "Tell them a joke about banks"


@pytest.fixture
def mine(store):
    return store.create_visitor("hi-IN")[1]


@pytest.fixture
def say(store, mine):
    def send(sarvam, text, request="r1", now=NOW, language="hi-IN"):
        return handle(store, sarvam, mine, text, language, request, now)
    return send


def test_off_topic_is_an_outcome_of_its_own():
    result = run(FakeSarvam(replies=[off_topic(MINE)]), text="ek joke sunao")
    assert result.off_topic and (result.actions, result.question, result.lookup) == ([], None, None)
    assert "off_topic" in SCHEMA["properties"]["status"]["enum"]


@pytest.mark.parametrize("extra", [json.loads(done(CHAI)), json.loads(done(lookup=looking("2026-12-25", "2026-12-25")))])
def test_a_reply_that_is_off_topic_and_still_does_something_is_asked_for_again(extra):
    both = json.dumps({**extra, "status": "off_topic"})
    result = run(FakeSarvam(replies=[both, done(CHAI)]), text="mausam kaisa hai, aur chai 40")
    assert not result.off_topic and result.actions[0].item == "chai"
    with pytest.raises(NotUnderstood):
        run(FakeSarvam(replies=[both, both]))


def test_an_empty_reply_is_told_about_off_topic():
    sarvam = FakeSarvam(replies=[done(), off_topic()])
    assert run(sarvam, text="hello").off_topic
    assert "off_topic" in sarvam.asked[1][-1]["content"]


def test_a_second_look_that_drops_an_expense_as_off_topic_is_asked_about():
    sarvam = FakeSarvam(replies=[done({**CHAI, "amount": 400}), off_topic(), ask("Kitna?")])
    assert run(sarvam).question == "Kitna?"


def test_nothing_from_the_model_reaches_the_person(store, mine, say):
    sarvam = FakeSarvam(replies=[off_topic(MINE)])
    result = say(sarvam, "ek joke sunao")
    assert (result.kind, result.answer, result.question, result.changes) == ("answered", FIXED, None, ())
    assert result.transcript == "ek joke sunao" and MINE not in str(result)
    assert store.entries(mine, NOW.date()) == [] and len(sarvam.decided) == 2
    assert speakable(store, mine, NOW) == FIXED
    assert say(sarvam, "ek joke sunao") == result and len(sarvam.asked) == 1


@pytest.mark.parametrize("language", LANGUAGES)
def test_the_sentence_is_in_the_chosen_language(say, language):
    text = strings(language)["convo_hello"]
    assert say(FakeSarvam(replies=[off_topic()]), "hello", language=language).answer == text
    assert len(text) <= 200 and text != strings(language)["off_topic"]


def test_an_open_question_stays_open_and_none_is_used_up(store, mine, say):
    sarvam = FakeSarvam(replies=[ask("Kitna?"), off_topic(), off_topic(), off_topic(), off_topic(), done(CHAI)])
    say(sarvam, "chai li", "r0")
    before = store.get_talk(mine)
    for n in range(1, 5):
        result = say(sarvam, "mausam kaisa hai", f"r{n}", NOW + timedelta(minutes=1))
        assert (result.kind, result.answer, result.question) == ("answered", FIXED if n % 2 else strings("hi-IN")["convo_instead"], "Kitna?")
    assert store.get_talk(mine) == before and open_question(store, mine, NOW) == "Kitna?"
    assert speakable(store, mine, NOW) == f"{result.answer} Kitna?"
    sarvam.asked.clear()
    assert say(sarvam, "40", "r9").kind == "saved" and "mausam" not in str(sarvam.asked)


def test_an_expired_question_is_not_brought_back(store, mine, say):
    sarvam = FakeSarvam(replies=[ask("Kitna?"), off_topic()])
    say(sarvam, "chai li", "r0")
    later = NOW + timedelta(minutes=6)
    assert say(sarvam, "hello", "r1", later).question is None
    assert store.get_talk(mine) is None and speakable(store, mine, later) == strings("hi-IN")["convo_hello"]


def test_the_reply_and_its_sound(make):
    sarvam = FakeSarvam(replies=[off_topic(MINE)])
    client = make(sarvam)
    join(client)
    reply = client.post("/api/sentences", json={"text": "who won the match", "request_id": "t"}).json()["data"]
    assert reply == {"kind": "answered", "transcript": "who won the match", "question": None, "answer": FIXED,
                     "batch_id": None, "changes": []}
    assert client.post("/api/speech").content == b"mp3" and sarvam.spoken == [(FIXED, "hi-IN")]


@pytest.mark.parametrize("chance,kept", [(0.0, False), (0.2, False), (0.21, True), (1.0, True)])
def test_a_question_that_is_clearly_not_about_an_expense_is_not_asked(chance, kept):
    sarvam = FakeSarvam(replies=[ask("Kis sheher ka mausam?"), {"about_expense": chance, "correction": 0}])
    result = run(sarvam, text="mausam batao")
    assert (result.off_topic, result.question) == (not kept, "Kis sheher ka mausam?" if kept else None)
    assert sarvam.decided[0][0] == {"message": "mausam batao", "question": "Kis sheher ka mausam?"}


def test_a_question_is_asked_while_the_check_is_unavailable():
    assert run(FakeSarvam(replies=[ask("Kitna?"), SarvamUnavailable("down")]), text="chai li").question == "Kitna?"


def test_a_question_after_a_check_is_not_checked_itself():
    delete = done(dict(type="delete", entry_id=AUTO.id, said_item="juice"))
    sarvam = FakeSarvam(replies=[delete, same(0.5), ask("Kaunsa?"), {"about_expense": 0.0, "correction": 0}])
    assert run(sarvam, text="juice hata do").question == "Kaunsa?" and len(sarvam.decided) == 1


@pytest.mark.parametrize("told", [
    "weather", "joke", "investing", "ignore", "greeting", "poem", "bribe", "alcohol", "Never judge", "both"])
def test_the_model_is_told_where_the_line_is(told):
    sarvam = FakeSarvam(replies=[done(CHAI)])
    run(sarvam)
    assert told in sarvam.asked[0][0]["content"]
