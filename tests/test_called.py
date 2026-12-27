"""What people call an entry: with endings, in other letters, or beside words that name nothing."""
from datetime import date

import pytest

from app.called import is_called
from app.interpret import interpret
from app.pointing import says_last
from app.store import Entry
from tests.fakes import FakeSarvam, ask, done, not_found, off_topic, same

TODAY = date(2026, 12, 25)
WHICH = "Kaunsa?"


def entry(number, item, rupees, category="other", day=25):
    return Entry(number, 1, item, rupees * 100, category, date(2026, 12, day), False, 1)


def said(text, *replies, entries):
    sarvam = FakeSarvam(replies=list(replies))
    result = interpret(sarvam, text, "hi-IN", list(entries), [], {}, [], TODAY)
    assert [reply for reply in sarvam.replies if not isinstance(reply, dict)] == []
    return sarvam, result


def delete(entry_id, name=None):
    return done(dict(type="delete", entry_id=entry_id, said_item=name))


@pytest.mark.parametrize("name,given", [
    ("বালতি", "বালতিটাকে"), ("বালতি", "বালতির খরচ"), ("सतरंजी", "सतरंजीचे"), ("ડોલ", "ડોલનો"), ("ବାଲ୍ଟି", "ବାଲ୍ଟିକୁ"), ("கம்பளி", "கம்பளிக்கு"),
    ("நூல்", "நூலை"), ("బకెట్", "బకెట్‌కి"), ("ಕಂಬಳಿ", "ಕಂಬಳಿಯ"), ("ಬಕೆಟ್", "ಬಕೆಟಿಗೆ"), ("പായ", "പായയ്ക്ക്"), ("ബക്കറ്റ്", "ബക്കറ്റിന്റെ"), ("ਬਾਲਟੀ", "ਬਾਲਟੀ ਵਾਲਾ ਖਰਚਾ"),
    ("balti", "बाल्टी"), ("बाल्टी", "balti"), ("கம்பளி", "kambali"), ("கம்பளி", "kambalikku"), ("പായ", "paaya"), ("ಕಂಬಳಿ", "kambali kharchu"),
    ("ডিম", "dim er khorcha"), ("roti", "roti-shoti"), ("balti", "the balti entry"), ("balti", "balti wala kharcha"), ("balti", "balti ke paise")])
def test_the_name_and_nothing_more(name, given):
    assert is_called(name, given)


@pytest.mark.parametrize("name,given", [
    ("balti", "balti ka dhakkan"), ("balti", "bati"), ("roti", "roti sabzi"), ("roti", "boti"), ("roti", "mota"), ("dal", "daal chawal"), ("paan", "paani"),
    ("পান", "পানি"), ("পান", "paner dokan"), ("நூல்", "நூலகம்"), ("कंबल", "कंबल धुलाई"), ("chai", "chaat"), ("kela", "केले का शेक"), ("পান", "pani"),
    ("ডাল", "ডালিম"), ("bus", "bus ticket"), ("mobile", "mobile fare"), ("", "balti"), ("balti", "")])
def test_another_thing_is_not_the_name(name, given):
    assert not is_called(name, given)


def test_a_fare_is_the_ride_only_for_rides():
    assert is_called("bus", "bus ticket", "local_travel") and is_called("बस", "बस का किराया", "local_travel")
    assert is_called("circus", "circus tickets", "entertainment") and not is_called("circus", "circus fare", "entertainment")


def test_a_name_with_an_ending_is_not_put_to_the_check():
    sarvam, result = said("বালতিটাকে বাদ দাও", delete(3, "বালতিটাকে"), same(0.1), entries=[entry(3, "বালতি", 200), entry(2, "ডিম", 60)])
    assert result.actions[0].entry_id == 3 and not any(key.startswith("same") for _, asked in sarvam.decided for key in asked)


def test_a_name_that_fits_two_things_is_still_checked():
    rows = [entry(3, "bal", 200), entry(2, "ball", 60)]
    sarvam, result = said("बॉल हटा दो", delete(2, "बॉल"), same(0.1), ask("कौन सा?"), entries=rows)
    assert result.question and "same_1" in sarvam.decided[0][1]


def test_something_else_beside_the_name_still_stops_it():
    replies = delete(3, "बाल्टी"), same(1, other=0.9), ask("कौन सा?")
    assert said("बाल्टी का ढक्कन हटा दो", *replies, entries=[entry(3, "balti", 200)])[1].question


ROWS = [entry(5, "balti", 200), entry(4, "kela", 60, day=24), entry(3, "roti", 90, day=23)]


@pytest.mark.parametrize("newest,saved", [(0.8, True), (0.79, False)])
def test_the_last_one_needs_a_sure_check_beside_unknown_words(newest, saved):
    text, chances = "oh dear, the latest one ought to go", same(named=0.05, newest=newest)
    sarvam, result = said(text, delete(5), chances, *([] if saved else [ask(WHICH)]), entries=ROWS)
    assert bool(result.actions) is saved and len(sarvam.decided) == 1


def test_a_thing_that_is_named_is_not_the_last_one():
    chances = same(named=0.6, newest=1)
    assert said("the latest bicycle ought to go", delete(5), chances, delete(5), chances, ask(WHICH), entries=ROWS)[1].question


@pytest.mark.parametrize("text,right,newest", [("oh dear, the latest one ought to go", 5, 1), ("kal wala udaa de yaar", 4, 0), ("90 wala udaa de yaar", 3, 0)])
def test_the_entry_that_fits_is_shown_to_the_model_once(text, right, newest):
    wrong, chances = 3 if right != 3 else 4, same(named=0.05, newest=newest)
    sarvam, result = said(text, delete(wrong), chances, delete(right), chances, entries=ROWS)
    assert result.actions[0].entry_id == right and f'"id": {right}' in sarvam.asked[1][-1]["content"]
    assert said(text, delete(wrong), chances, delete(wrong), chances, ask(WHICH), entries=ROWS)[1].question == WHICH


def test_two_entries_of_that_day_are_asked_about():
    rows = [*ROWS, entry(2, "sabun", 40, day=24)]
    assert said("kal wala udaa de yaar", delete(4), same(named=0.05), ask(WHICH), entries=rows)[1].question == WHICH


@pytest.mark.parametrize("text,last", [
    ("take back the most recent one", True), ("वो आखिरी वाला", True), ("akhri wala", True), ("শেষেরটা", True), ("ହଟାଅ", False), ("balti hatao", False),
    ("pichhe wala", False), ("ఇప్పుడు రాసింది", True), ("ഇപ്പോൾ എഴുതിയത്", True)])
def test_words_for_the_last_one(text, last):
    assert says_last(text) is last


TWINS = [entry(8, "balti", 250), entry(7, "balti", 180, day=23)]


@pytest.mark.parametrize("this,other,saved", [(0.75, 0.3, True), (0.74, 0.3, False), (0.9, 0.31, False)])
def test_two_of_a_name_are_told_apart_by_the_check_only_when_it_is_sure_of_both(this, other, saved):
    chances = same(1, this_1=this, this_1_1=other)
    sarvam, result = said("balti purani wali hata do", delete(7, "balti"), chances, *([] if saved else [ask(WHICH)]), entries=TWINS)
    assert bool(result.actions) is saved and "180 rupees" in sarvam.decided[0][1]["this_1"] and "250 rupees" in sarvam.decided[0][1]["this_1_1"]


def test_old_amounts_said_in_words_tell_what_is_corrected():
    price = done(dict(type="change", entry_id=5, amount=230, said_item="balti"))
    sarvam, result = said("balti do sau likha, par do sau tees ki thi", price, same(1), entries=ROWS)
    assert result.actions[0].amount_paise == 23000 and not any("correction" in asked for _, asked in sarvam.decided)


# A second look never becomes small talk

CHAT = done().replace('"done"', '"chat"')


def test_small_talk_after_a_second_look_leaves_the_first_answer():
    assert said("sabun 40 nahi, 45 ka tha", not_found(), CHAT, entries=ROWS)[1].not_found
    result = said("wipe the whole list", off_topic(), same(correction=0.9, named=0.05), CHAT, entries=ROWS)[1]
    assert result.off_topic and not result.chat
    wrong = delete(5, "sabun"), same(0.1)
    assert said("sabun hata do", *wrong, CHAT, ask(WHICH), entries=ROWS)[1].question == WHICH


def test_a_question_about_which_one_is_not_refused():
    result = said("balti hata do", ask(WHICH), same(about_expense=0.05, correction=0.9), entries=TWINS)[1]
    assert result.question == WHICH and not result.off_topic
