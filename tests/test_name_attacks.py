"""Ways in which a name could still lead to the wrong entry, to a denial or to a purchase."""
import json
from contextlib import suppress
from datetime import timedelta

import pytest

from app.interpret import NotUnderstood, interpret
from app.names import phrases, stands_alone, without
from app.recording import handle
from app.sarvam import SarvamUnavailable
from app.store import Entry
from tests.fakes import FakeSarvam, ask, done, holding, looking, not_found, off_topic, same
from tests.test_names import BREAD, KNIFE, MILK, TODAY, WHICH, add, cost, delete, said
from tests.test_not_found import NOW

DOWN = SarvamUnavailable("down")
RENT = Entry(9, 1, "rent", 90000, "rent_society", TODAY, False, 1)
TRUE = dict(nameless=0, naming=1)
POINTING = dict(nameless=1, naming=0)


def talk(first, question):
    return [{"role": "user", "content": first}, {"role": "assistant", "content": question}]


def entry(item, number=1, rupees=40, day=TODAY):
    return Entry(number, 1, item, rupees * 100, "other", day, False, 1)


# I1

@pytest.mark.parametrize("first,question,text,reply", [
    ("bread knife galat hai", "Kitna tha?", "150", cost("bread", 150)),
    ("bread knife hata do", "Aaj wala ya kal wala?", "aaj wala", delete("bread")),
    ("woh galat hai", "Bread knife kitne ka tha?", "150", cost(None, 150)),
    ("woh galat hai", "Bread knife kitne ka tha?", "150", cost("bread", 150)),
    ("woh galat hai", "Kya bread knife hatana hai?", "haan", delete(None))])
@pytest.mark.parametrize("answers", ["truth", "down"])
def test_a_name_from_before_is_checked_for_a_longer_one(first, question, text, reply, answers):
    chances = same(1.0, longer=holding("bread knife"), **POINTING) if answers == "truth" else DOWN
    _, result = said(text, reply, chances, ask(WHICH), entries=[BREAD, RENT], talk=talk(first, question))
    assert result.question == WHICH


def test_a_name_from_before_that_stands_alone_still_counts():
    chances = same(1.0, longer=holding("bread knife"), **POINTING)
    earlier = talk("bread galat hai", "Kitna tha?")
    assert said("150", cost("bread", 150), chances, entries=[BREAD, RENT], talk=earlier)[1].actions
    earlier = talk("woh galat hai", "Kya bread hatana hai?")
    assert said("haan", delete(None), chances, entries=[BREAD, RENT], talk=earlier)[1].actions


# I2

@pytest.mark.parametrize("language,text,name,whole", [
    ("hi-IN", "nariyal ka pani hata do", "pani", "nariyal ka pani"), ("hi-IN", "नारियल का पानी हटा दो", "पानी", "नारियल का पानी"),
    ("pa-IN", "ਨਾਰੀਅਲ ਦਾ ਪਾਣੀ ਹਟਾ ਦਿਓ", "ਪਾਣੀ", "ਨਾਰੀਅਲ ਦਾ ਪਾਣੀ"),
    ("gu-IN", "નારિયેળ નું પાણી કાઢી નાખો", "પાણી", "નારિયેળ નું પાણી")])
def test_two_words_before_a_name_are_checked(language, text, name, whole):
    chances = same(longer=holding(whole))
    question = f"{text.split()[0]}?"
    _, result = said(text, delete(name), chances, ask(question), entries=[entry(name), RENT], language=language)
    assert result.question == question


@pytest.mark.parametrize("item,text,expected", [
    ("paper", "paper", []), ("paper", "kela hata do", []), ("paper", "paper 40", []), ("paper", "40 paper aaj", []),
    ("paper", "remove the old paper plates please now",
     ["old paper", "the old paper", "paper plates", "paper plates please"]),
    ("paper", "paper 40, paper plates 20", ["paper plates"]),
    ("paper", "paper, plates hata do", ["paper plates", "paper plates hata"]), ("paper", "milk 20, paper, 40", []),
    ("paper", "பழைய paper", ["பழைய paper"]), ("7up", "7up 20", []), ("milk bread", "milk bread 40", []),
    ("milk bread", "milk aur bread", []), ("दूध", "दूध पाउडर हटाओ", ["दूध पाउडर", "दूध पाउडर हटाओ"]),
    # A stop, quotes or a word with a figure in it may be inside a name.
    ("paper", "delete. Paper!", ["delete paper"]), ("bread", "bread. knife hata", ["bread knife", "bread knife hata"]),
    ("bread", 'bread "knife"', ["bread knife"]), ("vitamin", "vitamin b12", ["vitamin b12"]),
    ("bread", "bread 40rs nahi", [])])
def test_words_that_could_make_a_name_longer(item, text, expected):
    assert phrases(item, text) == expected


def test_a_name_said_in_pieces_is_asked_about():
    whole = entry("milk bread")
    for name in ("milk bread", None):
        reply = delete(name)
        chances = same(0.0, placed=0)
        assert said("milk aur bread hatao", reply, *([chances] if name else []), reply, ask(WHICH),
                    entries=[whole, RENT])[1].question == WHICH


# I3

@pytest.mark.parametrize("text,reply", [
    ("delete the bread, not the bread knife", delete("bread", 2)), ("bread hata do, bread knife nahi", delete("bread", 2)),
    ("bread 40 nahi 45, bread knife theek hai", cost("bread", 45, 2)), ("the breads, not the bread knife", delete("breads", 2)),
    ("bread hata do", delete("bread knife", 1))])
def test_a_name_that_fits_another_entry_better_is_asked_about(text, reply):
    assert said(text, reply, same(1.0), ask(WHICH), entries=[BREAD, KNIFE])[1].question == WHICH


def test_no_name_at_all_does_not_pick_one_of_two_names_said():
    reply = delete(None, 2)
    text = "delete the bread, not the bread knife"
    assert said(text, reply, reply, ask(WHICH), entries=[BREAD, KNIFE])[1].question == WHICH


# I4

@pytest.mark.parametrize("name", ["ब्रेड", None])
def test_a_listed_name_that_was_said_needs_no_second_look(name):
    sarvam, result = said("bread hata do", delete(name), same(1.0))
    assert result.actions and len(sarvam.asked) == 1


def test_a_name_that_is_not_the_one_in_the_sentence_is_asked_about():
    assert said("bread hata do", delete("जूस"), same(0.0), ask(WHICH))[1].question == WHICH


@pytest.mark.parametrize("before", [[not_found()], [off_topic(), same(alters=1.0)]])
def test_a_listed_name_is_never_denied(before):
    _, result = said("bread hata do", *before, same(longer=0) if len(before) == 1 else not_found(),
                     not_found() if len(before) == 1 else same(longer=0), ask(WHICH))
    assert result.question == WHICH and not result.not_found


@pytest.mark.parametrize("chance", [0.21, 0.9])
def test_a_listed_name_in_another_script_is_never_denied(chance):
    _, result = said("ब्रेड हटा दो", not_found(), same(listed=chance), not_found(), ask("कौन सा?"))
    assert result.question == "कौन सा?"


def test_a_second_look_after_a_denial_may_find_the_entry():
    assert said("ब्रेड हटा दो", not_found(), same(listed=0.9), delete("ब्रेड"), same(1.0))[1].actions


def test_a_longer_name_or_an_unlisted_one_is_denied_at_once():
    for text, chances in (("bread knife hata do", same(longer=holding("bread knife"))), ("juice hata do", same())):
        sarvam, result = said(text, not_found(), chances)
        assert result.not_found and len(sarvam.asked) == 1


def test_a_word_that_only_starts_like_a_listed_name_is_not_that_name():
    sarvam, result = said("chairs hata do", not_found(), same(), entries=[entry("chai"), RENT])
    assert result.not_found and len(sarvam.asked) == 1 and '"chai"' in sarvam.decided[0][1]["listed"]


def test_a_listed_name_beside_the_one_given_is_not_denied():
    text = "bread knife nahi, bread hata do"
    assert said(text, delete("bread knife"), same(0.0), ask(WHICH), entries=[BREAD, RENT])[1].question == WHICH
    both = same(longer=holding("bread knife"))
    assert said(text, not_found(), both, not_found(), ask(WHICH), entries=[BREAD, RENT])[1].question == WHICH


def test_a_listed_name_is_not_denied_when_a_purchase_is_made_of_it():
    replies = not_found(), add("bread", 40), same(correction=1), ask(WHICH)
    assert said("bread 40 hata do", *replies)[1].question == WHICH


# I5

@pytest.mark.parametrize("language,text,given,spoken", [
    ("ta-IN", "பழத்தை நீக்கு", "பழம்", "பழத்தை"), ("ta-IN", "புத்தகத்தை நீக்கு", "புத்தகம்", "புத்தகத்தை"),
    ("mr-IN", "दुधाचा खर्च काढ", "दूध", "दुधाचा"), ("hi-IN", "kele hata do", "kela", "kele"),
    ("en-IN", "delete the strawberries", "strawberry", "strawberries"), ("hi-IN", "ब्रेड हटा दो", "bread", "ब्रेड")])
def test_a_name_with_any_ending_or_script_is_found_without_a_second_look(language, text, given, spoken):
    chances = same(1.0, placed=holding(spoken))
    sarvam, result = said(text, delete(given), chances, entries=[entry(given), RENT], language=language)
    assert result.actions and (len(sarvam.asked), len(sarvam.decided)) == (1, 2)
    assert f'"{spoken}"' in sarvam.decided[1][1]["same_1"]


def test_a_found_word_is_still_checked_for_a_longer_name():
    chances = same(1.0, placed=holding("ब्रेड"), longer=holding("ब्रेड चाकू"))
    assert said("ब्रेड चाकू हटा दो", delete("bread"), chances, ask("कौन सा?"))[1].question == "कौन सा?"


# The smaller ones

def test_too_many_phrases_are_not_sent_but_asked_about():
    text = " ".join(f"{a}{b} bread" for a in "abcdefgh" for b in "klmnopqr")
    sarvam, result = said(text, delete("bread"), ask(WHICH))
    assert result.question == WHICH and [key for _, asked in sarvam.decided for key in asked] == [
        "about_expense", "correction"]


@pytest.mark.parametrize("text", ["bread. knife hata do", 'bread "knife" hata do', "bread (knife) hata do"])
def test_punctuation_does_not_hide_a_longer_name(text):
    assert said(text, delete("bread"), same(longer=holding("bread knife")), ask(WHICH))[1].question == WHICH


@pytest.mark.parametrize("chance,kept", [(0.0, False), (0.2, False), (0.9, True)])
def test_a_question_after_the_look_at_off_topic_is_checked(chance, kept):
    _, result = said("yeh gaana hata do", off_topic(), same(alters=0.6), ask("Kaunsa gaana?"), same(about_expense=chance))
    assert (result.off_topic, bool(result.question)) == (not kept, kept)


@pytest.mark.parametrize("other,saved", [(0.49, True), (0.5, False)])
def test_another_entry_for_the_same_thing_is_asked_about(other, saved):
    both = [entry("milk"), entry("doodh", 2, 66, TODAY - timedelta(1))]
    rest = [] if saved else [ask("कौन सा?")]
    assert bool(said("दूध हटा दो", delete("दूध"), same(1.0, other=other), *rest, entries=both)[1].actions) is saved
    assert said("66 वाला दूध हटा दो", delete("दूध", 2), same(1.0, other=1.0), entries=both)[1].actions


@pytest.mark.parametrize("more,saved", [
    ({}, True), ({"naming": 0.21}, False), ({"thing": 0.21}, False), ({"nameless": 0.89}, False), ({"other": 0.21}, False)])
def test_a_name_that_only_points_means_the_latest_entry(more, saved):
    chances = same(0.0, **{**POINTING, "thing": 0, **more})
    rest = [] if saved else [ask(WHICH)]
    _, result = said("last entry hata do", delete("last entry", 9), chances, *rest, entries=[BREAD, RENT])
    assert bool(result.actions) is saved
    assert said("last entry hata do", delete("last entry", 1), chances, ask(WHICH), entries=[BREAD, RENT])[1].question


def test_a_check_that_is_down_is_not_waited_for_twice():
    sarvam, result = said("ब्रेड 45 का था", cost("ब्रेड", 45), DOWN, ask("कौन सा?"))
    assert result.question and len(sarvam.decided) == 1


def test_slow_checks_do_not_add_up(monkeypatch):
    clock = [0.0]
    monkeypatch.setattr("app.interpret.time.monotonic", lambda: clock[0])

    def slow(question):
        clock[0] += 2.1
        return 1.0

    _, result = said("ब्रेड 45 का था", cost("ब्रेड", 45), same(slow), ask("कौन सा?"), entries=[BREAD])
    assert result.question and clock[0] < 3


def test_an_off_topic_look_a_name_in_another_script_and_a_new_price_cost_four_checks():
    chances = same(1.0, placed=holding("ब्रेड"), alters=1.0)
    sarvam, _ = said("ब्रेड 45 का था", off_topic(), chances, cost("bread", 45), chances)
    assert len(sarvam.decided) == 4


# Purchases

YES = talk("juice 40 hata do", "Kya juice 40 wala hatana hai?")


@pytest.mark.parametrize("chance,saved", [(0.1, True), (0.21, False), (1.0, False)])
def test_yes_to_a_removal_does_not_buy_it_again(chance, saved):
    rest = [] if saved else [ask(WHICH)] if chance < 0.8 else []
    _, result = said("haan", add("juice", 40), same(correction=chance), *rest, talk=YES)
    assert bool(result.actions) is saved


def test_the_price_as_an_answer_costs_no_check():
    sarvam, result = said("40", add("juice", 40), talk=talk("juice liya", "Kitna?"))
    assert result.actions and sarvam.decided == []


@pytest.mark.parametrize("chance,saved", [(0.0, True), (0.5, False)])
def test_a_purchase_after_an_unreadable_reply_is_checked(chance, saved):
    broken = '{"status":"not_found","question":nul'
    _, result = said("juice 40 hata do", broken, add("juice", 40), same(correction=chance), *([] if saved else [ask(WHICH)]))
    assert bool(result.actions) is saved


def test_an_answer_to_our_question_about_which_entry_does_not_buy(store):
    mine = store.create_visitor("hi-IN")[1]
    handle(store, FakeSarvam(replies=[add("bread", 40)]), mine, "bread 40", "hi-IN", "r0", NOW)
    [bread] = store.entries(mine, TODAY)
    first = FakeSarvam(replies=[delete("जूस", bread.id), same(0.0), delete("जूस", bread.id), ask("Kaunsa?")])
    assert handle(store, first, mine, "juice hata do", "hi-IN", "r1", NOW).kind == "ask"
    second = FakeSarvam(replies=[add("juice", 40), same(correction=0.5), ask("Naya?")])
    assert handle(store, second, mine, "40 wala", "hi-IN", "r2", NOW).question == "Naya?"


def test_reading_a_lookup_is_unchanged():
    spent = done(lookup=looking("2026-12-25", "2026-12-25", item="bread"))
    assert said("bread pe kitna gaya", spent, same(asks=1.0))[1].lookup and json.loads(spent)["lookup"]


# Round 2

@pytest.mark.parametrize("text,reply", [
    ("bread ke saath wala juice 45 ka tha, 40 nahi", cost(None, 45)), ("bread ki dukaan se liya juice hata do", delete(None)),
    ("juice jo bread ke saath liya hata do", delete(None)), ("woh juice, bread nahi", delete(None)),
    ("bread 45 juice 40", cost(None, 45))])
def test_without_a_name_an_entry_named_in_passing_is_not_touched(text, reply):
    sarvam, result = said(text, reply, reply, ask(WHICH))
    assert result.question == WHICH and "said_item" in sarvam.asked[1][-1]["content"]


@pytest.mark.parametrize("text", ["bread hata do", "delete the bread", "bread", "aaj bread hatao"])
def test_without_a_name_a_plain_request_still_needs_one_chat_call(text):
    sarvam, result = said(text, delete(None), *([] if text == "bread" else [same(longer=0)]))
    assert result.actions and len(sarvam.asked) == 1


def test_without_a_name_the_words_beside_the_only_one_said_are_checked():
    text = "bread wala juice"
    assert said(text, delete(None), same(longer=holding("bread wala juice")), ask(WHICH))[1].question == WHICH


@pytest.mark.parametrize("before", [[not_found()], [off_topic(), {"alters": 1.0}]])
def test_an_entry_is_not_denied_while_the_check_gives_no_answer(before):
    rest = [DOWN, not_found()] if len(before) == 1 else [not_found(), DOWN]
    assert said("ब्रेड हटा दो", *before, *rest, ask("कौन सा?"))[1].question == "कौन सा?"


def test_nothing_is_denied_wrongly_with_an_empty_list():
    sarvam, result = said("bread hata do", not_found(), entries=[])
    assert result.not_found and sarvam.decided == []


@pytest.mark.parametrize("name", ["chai", None])
def test_an_answer_is_no_yes_when_only_some_checks_were_answered(name):
    earlier = talk("wo galat hai", "Kya kal wali chai hatani hai?")
    names = same(1.0, longer=0)
    _, result = said("nahi, wo dusra", delete(name), names, DOWN, ask(WHICH), entries=[entry("chai"), RENT], talk=earlier)
    assert result.question == WHICH


def test_a_price_said_again_in_an_answer_may_be_a_removal():
    earlier = talk("juice 40 hata do", "Kaunsa juice?")
    assert said("haan 40 wala", add("juice", 40), same(correction=0.5), ask(WHICH), talk=earlier)[1].question == WHICH


@pytest.mark.parametrize("chance,checked", [(0.2, False), (0.21, True), (None, False)])
def test_our_question_about_a_removal_is_remembered(store, chance, checked):
    mine = store.create_visitor("hi-IN")[1]
    answer = DOWN if chance is None else same(about_expense=1.0, correction=chance)
    first = FakeSarvam(replies=[ask("Kaunsa juice?"), answer])
    assert handle(store, first, mine, "juice hata do", "hi-IN", "r1", NOW).kind == "ask" and len(first.decided) == 1
    second = FakeSarvam(replies=[add("juice", 40), *([same(correction=0.5), ask("Naya?")] if checked else [])])
    assert handle(store, second, mine, "40 wala", "hi-IN", "r2", NOW).kind == ("ask" if checked else "saved")


@pytest.mark.parametrize("item,given,text", [
    ("nariyalpani", "nariyalpani", "nariyal pani hatao"), ("nariyal pani", "nariyal pani", "nariyalpani hatao"),
    ("nariyal pani", "nariyal pani", "nariyalpanika hatao"), ("नारियलपानी", "नारियल पानी", "नारियल पानी हटाओ"),
    ("nariyalpani", None, "nariyal pani hatao")])
def test_a_name_written_as_one_word_or_two_is_the_same(item, given, text):
    sarvam, result = said(text, delete(given), same(1.0), entries=[entry(item), RENT])
    assert result.actions and not any(key.startswith("placed") for _, asked in sarvam.decided for key in asked)


def test_a_longer_name_listed_as_one_word_is_seen():
    both = [BREAD, entry("breadknife", 2)]
    assert said("bread knife hatao", delete("bread"), same(1.0), ask(WHICH), entries=both)[1].question == WHICH


# A character the person types is never a marker

@pytest.mark.parametrize("text", [
    "bread hata do |", "bread | hata do", "| bread hata do", "bread| hata do", "bread hata|do", "|bread| hata do",
    "bread hata do ||| | |", "bread hata do।", "bread hata do ॥", "bread। hata do", "bread hata do {x} | %s"])
@pytest.mark.parametrize("name", [None, "bread", "ब्रेड"])
def test_a_bar_or_a_danda_changes_nothing(text, name):
    reply = delete(name)
    more = "%s" in text and name is None
    _, result = said(text, reply, *([reply, ask(WHICH)] if more else [same(1.0, longer=0)]))
    assert result.question == WHICH if more else result.actions


@pytest.mark.parametrize("text", ["juice | bread | 45", "|", "| | bread", "a|b|c hata do"])
def test_bars_never_break_a_request(text):
    for replies in ([delete(None)] * 2, [not_found(), same(), not_found()]):
        sarvam = FakeSarvam(replies=[*replies, ask(WHICH), ask(WHICH)])
        # Giving up is an answer the app knows. Any other error would reach the person as a crash.
        with suppress(NotUnderstood):
            interpret(sarvam, text, "hi-IN", [BREAD, entry("a | b", 2)], [], {}, [], TODAY)


def test_a_gap_is_not_a_word_of_a_name():
    assert without(["bread"], "milk bread powder") == ["milk", "powder"]
    assert without(["bread"], "bread | bread") == without([], "|") == []
    assert not stands_alone("bread", "milk bread powder") and stands_alone("bread", "bread hata do |")
