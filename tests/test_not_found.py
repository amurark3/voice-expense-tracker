"""Changing or deleting something that is not in the list: one fixed sentence, and nothing similar is touched."""
import json
from datetime import date, datetime, timedelta

import pytest

from app.i18n import LANGUAGES, strings
from app.instructions import SCHEMA
from app.interpret import NotUnderstood, interpret
from app.recording import handle, open_question, speakable
from app.rules import INDIA
from app.sarvam import SarvamUnavailable
from app.speech import words_around
from app.store import Entry
from tests.calls import join
from tests.fakes import CHAI, FakeSarvam, ask, done, looking, not_found, same

NOW = datetime(2026, 12, 25, 20, 0, tzinfo=INDIA)
TODAY = NOW.date()
FIXED = strings("hi-IN")["not_found"]
PAPER = Entry(1, 1, "paper", 4000, "home_items", TODAY, False, 1)
MILK = Entry(2, 1, "milk", 6600, "milk_dairy", TODAY, False, 1)
ANSWER = "Kaunsa kharcha?"


def said(text, *replies, entries=(PAPER, MILK), talk=()):
    sarvam = FakeSarvam(replies=list(replies))
    result = interpret(sarvam, text, "hi-IN", list(entries), [], {}, list(talk), TODAY)
    assert sarvam.replies == []
    return sarvam, result


def delete(*entry_ids):
    return done(*[dict(type="delete", entry_id=entry_id) for entry_id in entry_ids])


def cost(entry_id, amount):
    return done(dict(type="change", entry_id=entry_id, amount=amount))


def test_the_model_can_say_that_it_is_not_there():
    sarvam, result = said("kela hata do", not_found())
    assert result.not_found and not result.off_topic
    assert (result.actions, result.question, result.lookup, sarvam.decided) == ([], None, None, [])
    assert "not_found" in SCHEMA["properties"]["status"]["enum"]


@pytest.mark.parametrize("extra", [json.loads(done(CHAI)), json.loads(done(lookup=looking("2026-12-25", "2026-12-25")))])
def test_a_reply_that_finds_nothing_and_still_does_something_is_asked_for_again(extra):
    both = json.dumps({**extra, "status": "not_found"})
    sarvam, result = said("chai 40, aur kela hata do", both, ask(ANSWER))
    assert result.question == ANSWER and "ask" in sarvam.asked[1][-1]["content"]
    with pytest.raises(NotUnderstood):
        said("chai 40, aur kela hata do", both, both)


def test_the_hint_is_only_for_changes_and_removals():
    sarvam, _ = said("chai 40", done({**CHAI, "amount": -1}), done(CHAI))
    assert "not_found" not in sarvam.asked[1][-1]["content"]


def test_an_unknown_entry_is_answered_with_a_hint_about_not_found():
    sarvam, result = said("kela hata do", delete(99), not_found())
    assert result.not_found and "not_found" in sarvam.asked[1][-1]["content"]


BUS = dict(type="add", item="bus", amount=25, category="local_travel")


def test_a_price_makes_the_model_look_again_so_that_a_purchase_is_not_lost():
    sarvam, result = said("bus 20, nahi 25", not_found(), done(BUS), done(BUS))
    assert [a.amount_paise for a in result.actions] == [2500]
    assert "settled on" in sarvam.asked[1][-1]["content"] and len(sarvam.asked) == 3


def test_a_listed_name_makes_the_model_look_again():
    sarvam, result = said("paper hata do", not_found(), delete(1), same(1.0))
    assert result.actions[0].entry_id == 1 and '["paper"]' in sarvam.asked[1][-1]["content"]


def test_the_second_look_is_checked_like_any_other_reply():
    assert said("paper plates hata do", not_found(), delete(1), same(0.5, longer=0.9))[1].not_found
    assert said("paper plates hata do", not_found(), delete(1), same(0.5, longer=0.5), ask(ANSWER))[1].question == ANSWER
    sarvam, result = said("paper plates hata do", not_found(), not_found())
    assert result.not_found and (len(sarvam.asked), len(sarvam.decided)) == (2, 0)


def test_a_second_look_at_a_lookup_that_finds_nothing_keeps_the_lookup():
    plain = done(lookup=looking("2026-12-21", "2026-12-25"))
    _, result = said("paper pe kitna gaya", plain, not_found())
    assert result.lookup and not result.not_found


@pytest.mark.parametrize("told", ["always on topic", "not_found", "paper plates", "nickname"])
def test_the_model_is_told_what_is_not_there(told):
    assert told in said("kela hata do", not_found())[0].asked[0][0]["content"]


@pytest.mark.parametrize("text,reply,answer", [
    ("kela hata do", delete(1), same(0.1)),
    ("kela 40 nahi, 45 tha", cost(1, 45), same(0.0)),
    ("kela 45 ka tha", cost(1, 45), same(0.0)),
    ("paper plates hata do", delete(1), same(0.6, longer=0.8)),
    ("the paper plates were 45, not 40", cost(1, 45), same(0.6, longer=0.9))])
def test_a_different_product_with_nothing_else_that_fits_is_not_found(text, reply, answer):
    sarvam, result = said(text, reply, answer)
    assert result.not_found and len(sarvam.asked) == 1


def test_two_things_that_are_both_not_there():
    rent = Entry(3, 1, "rent", 900000, "rent_society", TODAY, False, 1)
    answer = same(0.6, 0.6, longer=0.9)
    _, result = said("the paper plates and milk powder must go", delete(1, 2), answer, entries=(PAPER, MILK, rent))
    assert result.not_found


@pytest.mark.parametrize("text,reply,answer", [
    ("kela hata do", delete(1), same(0.1, other=0.3)),
    ("kela hata do", delete(1), same(0.1, nameless=0.3)),
    ("kela hata do", delete(1), same(0.3)),
    ("kela 45 ka tha", cost(1, 45), same(0.0, correction=0.7)),
    ("paper plates hata do", delete(1), same(0.6, longer=0.79)),
    ("paper plates hata do", delete(1), same(1.0, longer=1.0)),
    ("kal wala paper hata do", delete(1), same(0.1)),
    ("sab hata do", delete(1, 2), same(0.0, 0.0)),
    ("kela aur milk hata do", delete(1, 2), same(0.0, 1.0)),
    ("kela 50, aur kela hata do", done(dict(type="add", item="kela", amount=50), dict(type="delete", entry_id=1)),
     same(0.0)),
    ("kela hata do", delete(1), SarvamUnavailable("down"))])
def test_any_doubt_about_that_becomes_a_question(text, reply, answer):
    _, result = said(text, reply, answer, ask(ANSWER))
    assert (result.question, result.not_found, result.actions) == (ANSWER, False, [])


@pytest.mark.parametrize("longer,saved", [(0.0, True), (0.2, True), (0.21, False), (0.5, False), (0.79, False)])
def test_a_name_with_another_word_beside_it_must_clearly_stand_alone(longer, saved):
    _, result = said("paper wala hata do", delete(1), same(1.0, longer=longer), *([] if saved else [ask(ANSWER)]))
    assert bool(result.actions) is saved


def test_a_name_with_another_word_beside_it_is_not_enough_while_the_check_is_unavailable():
    assert said("paper plates hata do", delete(1), SarvamUnavailable("down"), ask(ANSWER))[1].question == ANSWER


@pytest.mark.parametrize("text", ["paper 40 nahi 45", "Paper, 40 nahi, 45", "kal paper 40 nahi 45", "paper ₹40 nahi ₹45"])
def test_a_name_beside_only_numbers_and_days_needs_no_check(text):
    _, result = said(text, cost(1, 45), SarvamUnavailable("down"),
                     entries=[Entry(1, 1, "paper", 4000, "home_items", date(2026, 12, 24), False, 1)])
    assert result.actions[0].entry_id == 1


def test_the_questions_show_the_words_and_the_other_entries():
    sarvam, _ = said("yaar paper wala hata do", delete(1), same(1.0))
    questions = sarvam.decided[0][1]
    assert questions.keys() == {"same_1", "longer_1", "other"}
    assert '"yaar paper wala hata"' in questions["longer_1"] and '["milk"]' in questions["other"]
    assert said("कागज़ हटा दो", delete(1), same(1.0), entries=[PAPER])[0].decided[0][1].keys() == {"same_1", "nameless"}


@pytest.mark.parametrize("item,text,words", [
    ("paper", "paper", ""), ("paper", "kela hata do", ""), ("paper", "paper 40", ""), ("paper", "40 paper aaj", ""),
    ("paper", "delete. Paper!", ""), ("paper", "remove the old paper plates please now", "the old paper plates please"),
    ("paper", "paper 40, paper plates 20", "paper plates"),
    ("paper", "paper, plates hata do", "paper plates hata"), ("paper", "milk 20, paper, 40", ""), ("paper", "பழைய paper", "பழைய paper"),
    ("7up", "7up 20", ""), ("milk bread", "milk bread 40", ""), ("milk bread", "milk aur bread", "milk aur bread"),
    ("दूध", "दूध पाउडर हटाओ", "दूध पाउडर हटाओ")])
def test_words_that_could_make_a_name_longer(item, text, words):
    entry = Entry(1, 1, item, 4000, "other", TODAY, False, 1)
    assert words_around(entry, text) == words


@pytest.fixture
def mine(store):
    return store.create_visitor("hi-IN")[1]


@pytest.fixture
def say(store, mine):
    def send(sarvam, text, request="r1", now=NOW, language="hi-IN"):
        return handle(store, sarvam, mine, text, language, request, now)
    return send


@pytest.mark.parametrize("language", LANGUAGES)
def test_the_sentence_is_in_the_chosen_language(say, language):
    text = strings(language)["not_found"]
    result = say(FakeSarvam(replies=[not_found()]), "kela hata do", language=language)
    assert (result.kind, result.answer) == ("not_found", text)
    assert len(text) <= 200 and any(char.isdigit() for char in text) and text != strings(language)["off_topic"]


def test_nothing_is_changed_and_it_is_read_aloud(store, mine, say):
    say(FakeSarvam(replies=[done(CHAI)]), "chai 40", "r0")
    sarvam = FakeSarvam(replies=[not_found()])
    result = say(sarvam, "kela hata do")
    assert (result.kind, result.answer, result.question, result.changes) == ("not_found", FIXED, None, ())
    assert [e.item for e in store.entries(mine, TODAY)] == ["chai"]
    assert speakable(store, mine, NOW) == FIXED
    assert say(sarvam, "kela hata do") == result and len(sarvam.asked) == 1


def test_an_open_question_about_a_new_expense_stays_open(store, mine, say):
    sarvam = FakeSarvam(replies=[ask("Kitna?"), not_found(), done(CHAI)])
    say(sarvam, "chai li", "r0")
    before = store.get_talk(mine)
    result = say(sarvam, "kela hata do", "r1", NOW + timedelta(minutes=1))
    assert (result.kind, result.answer, result.question) == ("not_found", FIXED, "Kitna?")
    assert store.get_talk(mine) == {**before, "asked": 2} and open_question(store, mine, NOW) == "Kitna?"
    assert speakable(store, mine, NOW) == f"{FIXED} Kitna?"
    assert say(sarvam, "40", "r9").kind == "saved"


def test_a_question_does_not_come_back_for_ever(store, mine, say):
    sarvam = FakeSarvam(replies=[ask("Kaunsa hatana hai?"), *[not_found()] * 3])
    say(sarvam, "woh hata do", "r0")
    questions = [say(sarvam, "kela wala", f"r{n}").question for n in range(1, 4)]
    assert questions == ["Kaunsa hatana hai?"] * 2 + [None] and store.get_talk(mine) is None


def test_it_ends_our_own_question_about_which_entry_is_meant(store, mine, say):
    say(FakeSarvam(replies=[done(CHAI)]), "chai 40", "r0")
    [chai] = store.entries(mine, TODAY)
    unsure = [delete(chai.id), same(0.6, longer=0.5), ask(ANSWER)]
    sarvam = FakeSarvam(replies=[*unsure, delete(chai.id), same(0.6, longer=0.9)])
    assert say(sarvam, "chai patti hata do", "r1").question == ANSWER
    result = say(sarvam, "chai patti wala", "r2")
    assert (result.kind, result.question, store.get_talk(mine)) == ("not_found", None, None)
    assert speakable(store, mine, NOW) == FIXED


def test_the_reply_and_its_sound(make):
    sarvam = FakeSarvam(replies=[not_found()])
    client = make(sarvam)
    join(client)
    reply = client.post("/api/sentences", json={"text": "kela hata do", "request_id": "t"}).json()["data"]
    assert reply == {"kind": "not_found", "transcript": "kela hata do", "question": None, "answer": FIXED,
                     "batch_id": None, "changes": []}
    assert client.post("/api/speech").content == b"mp3" and sarvam.spoken == [(FIXED, "hi-IN")]
