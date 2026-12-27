"""A thing around an entry is not the entry, no total for people who asked for none, and nothing is denied that is there."""
from datetime import date

import pytest

from app.interpret import interpret
from app.sarvam import SarvamUnavailable
from app.store import Entry
from tests.fakes import FakeSarvam, ask, done, looking, not_found, same

TODAY = date(2026, 12, 25)
WHICH = "कौन सा?"


def entry(number, item, rupees, day=25, category="other"):
    return Entry(number, 1, item, rupees * 100, category, date(2026, 12, day), False, 1)


ROWS = [entry(5, "sofa", 9000, 22), entry(6, "घड़ा", 260, 24), entry(7, "coconut", 45)]


def said(text, *replies, entries=ROWS, language="hi-IN"):
    sarvam = FakeSarvam(replies=list(replies))
    result = interpret(sarvam, text, language, list(entries), [], {}, [], TODAY)
    assert [reply for reply in sarvam.replies if not isinstance(reply, dict)] == []
    return sarvam, result


def delete(number, name=None):
    return done(dict(type="delete", entry_id=number, said_item=name))


@pytest.mark.parametrize("text,name,item", [
    ("sofa ki marammat ka kharcha hatao", "sofa", "sofa"), ("the polishing of the sofa should go", "sofa", "sofa"),
    ("কলসির ঢাকনার খরচ মুছে দাও", "কলসির", "কলসি"), ("சோபா உறைக்கு கொடுத்ததை நீக்கு", "சோபா", "சோபா"), ("సోఫా రిపేరు ఖర్చు తీసేయి", "సోఫా", "సోఫా"),
    ("ಸೋಫಾ ರಿಪೇರಿ ಖರ್ಚು ತೆಗೆದುಹಾಕಿ", "ಸೋಫಾ", "ಸೋಫಾ"), ("સોફાના કવરનો ખર્ચ કાઢી નાખો", "સોફા", "સોફા")])
@pytest.mark.parametrize("other,saved", [(0.34, True), (0.35, False), (0.49, False)])
def test_other_words_beside_the_name_need_a_clearer_no(text, name, item, other, saved):
    reply, chances = delete(5, name), same(other=other)
    rest = [] if saved else [reply, chances, ask("Which one?" if text.isascii() else WHICH)]
    entries = [entry(5, item, 9000), entry(4, "soap", 40)]
    assert bool(said(text, reply, chances, *rest, entries=entries)[1].actions) is saved


def test_the_old_price_tells_which_entry_is_meant():
    price = done(dict(type="change", entry_id=5, amount=9500, said_item="sofa"))
    assert said("sofa bilkul 9000 ka nahi, 9500 ka tha", price, same(other=0.49))[1].actions


TOTAL = done(lookup=looking("2026-12-01", "2026-12-25", item="sofa"))


@pytest.mark.parametrize("text", ["sofa ka kharcha mitao", "சோபா செலவை அழி", "সোফার খরচ মোছো"])
def test_no_total_for_somebody_who_asked_for_none(text):
    sarvam, result = said(text, TOTAL, same(asks=0.05), TOTAL, ask(WHICH))
    assert result.question == WHICH and result.lookup is None
    assert "no total" in sarvam.asked[2][-1]["content"]


def test_what_they_wanted_instead_of_a_total_is_done_when_it_is_sure():
    text = "sofa ka kharcha mitao"
    assert said(text, TOTAL, same(asks=0.05), delete(5, "sofa"), same(1))[1].actions[0].entry_id == 5
    assert said(text, TOTAL, same(asks=0.05), delete(5, "sofa"), same(1, other=0.9), ask(WHICH))[1].question == WHICH
    assert said(text, TOTAL, same(asks=0.05), not_found())[1].not_found


def test_a_question_still_gets_its_total():
    assert said("sofa pe kitna gaya", TOTAL, same(asks=0.21))[1].lookup


@pytest.mark.parametrize("text", ["nariyal hatao", "நாரியல் வேண்டாம்", "drop the naariyal"])
def test_another_word_for_a_listed_thing_is_looked_at_again(text):
    chances = same(1, meant=lambda question: '"coconut"' in question)
    sarvam, result = said(text, not_found(), chances, delete(7, "nariyal"), same(1))
    assert result.actions[0].entry_id == 7 and '["coconut"]' in sarvam.asked[1][-1]["content"]
    question = "Which one?" if text.isascii() else WHICH
    assert said(text, not_found(), chances, not_found(), chances, ask(question))[1].question == question


@pytest.mark.parametrize("text", ["woh do sau saath wala nahi chahiye", "அந்த இருநூத்தி அறுபது வேண்டாம்", "that two sixty should go", "kal wala nahi chahiye"])
def test_an_entry_told_by_its_amount_or_day_is_shown_to_the_model(text):
    chances = same(meant=0, named=0.1)
    sarvam, result = said(text, not_found(), chances, delete(6), chances)
    assert result.actions[0].entry_id == 6 and '"id": 6' in sarvam.asked[1][-1]["content"]
    question = "Which one?" if text.isascii() else WHICH
    assert said(text, not_found(), chances, not_found(), chances, ask(question))[1].question == question


def test_a_named_thing_of_the_same_amount_is_not_there():
    sarvam, result = said("mez do sau saath wali hatao", not_found(), same(meant=0, named=0.9))
    assert result.not_found and len(sarvam.asked) == 1


def test_without_an_answer_the_first_reply_stands():
    assert said("mez hatao", not_found(), SarvamUnavailable("down"))[1].not_found
