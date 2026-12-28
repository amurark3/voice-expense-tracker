"""An entry is touched only when it is the thing the person means, whatever the model says."""
import json
from contextlib import suppress
from datetime import date, datetime, timedelta

import pytest

from app.instructions import ACTION_SCHEMA
from app.interpret import NotUnderstood, interpret
from app.names import find_name, says_more
from app.recording import handle
from app.rules import INDIA
from app.sarvam import SarvamUnavailable
from app.store import Entry
from tests.fakes import FakeSarvam, ask, done, holding, looking, not_found, off_topic, same

TODAY = date(2026, 12, 25)
NOW = datetime(2026, 12, 25, 20, 0, tzinfo=INDIA)
WHICH = "Kaunsa?"
DOWN = SarvamUnavailable("down")


def entry(item, number=1, rupees=40, day=TODAY):
    return Entry(number, 1, item, rupees * 100, "other", day, False, 1)


BREAD, KNIFE, MILK, RENT = entry("bread"), entry("bread knife", 2, 150), entry("milk", 3, 66), entry("rent", 9, 900)


def said(text, *replies, entries=(BREAD, RENT), talk=(), language="hi-IN"):
    sarvam = FakeSarvam(replies=list(replies))
    result = interpret(sarvam, text, language, list(entries), [], {}, list(talk), TODAY)
    assert sarvam.replies == []
    return sarvam, result


def kind(result):
    return next(name for name in ("not_found", "off_topic", "question", "actions") if getattr(result, name))


def delete(thing, entry_id=1):
    return done(dict(type="delete", entry_id=entry_id, said_item=thing))


def cost(thing, amount, entry_id=1):
    return done(dict(type="change", entry_id=entry_id, amount=amount, said_item=thing))


def add(item, amount):
    return done(dict(type="add", item=item, amount=amount))


def talk(first, question):
    return [{"role": "user", "content": first}, {"role": "assistant", "content": question}]


# Finding a name in what was said

@pytest.mark.parametrize("text,name,spoken", [
    ("ब्रेड वाली हटा दो", "ब्रेड", "ब्रेड"), ("পাউরুটিটা মুছে দাও", "পাউরুটি", "পাউরুটিটা"), ("பிரெட்டை நீக்கு", "பிரெட்", "பிரெட்டை"),
    ("పాలను తీసేయి", "పాలు", "పాలను"), ("भाजीचा खर्च काढ", "भाजी", "भाजीचा"), ("બ્રેડનો ખર્ચ કાઢી નાખો", "બ્રેડ", "બ્રેડનો"),
    ("ಹಾಲಿನ ಖರ್ಚು ತೆಗೆದುಹಾಕಿ", "ಹಾಲು", "ಹಾಲಿನ"), ("പാലിന്റെ ചെലവ് കളയൂ", "പാൽ", "പാലിന്റെ"), ("ਬ੍ਰੈੱਡ ਹਟਾ ਦਿਓ", "ਬ੍ਰੈੱਡ", "ਬ੍ਰੈੱਡ"),
    ("ପାଉଁରୁଟିଟା ହଟାଅ", "ପାଉଁରୁଟି", "ପାଉଁରୁଟିଟା"), ("delete the Breads", "bread", "breads"),
    ("breadstick aur bread", "bread", "bread"), ("Dr. Rao fees hatao", "Dr. Rao", "dr rao"),
    ("nariyal pani hatao", "nariyalpani", "nariyal pani"), ("nariyalpani hatao", "nariyal pani", "nariyalpani"),
    ("bread hata do", "juice", ""), ("bread aur knife", "bread knife", ""), ("bread", "", ""), ("bread?", "?", "")])
def test_a_name_is_found_as_it_was_spoken(text, name, spoken):
    assert find_name(name, text) == spoken


@pytest.mark.parametrize("text,more", [
    ("bread", False), ("Bread!", False), ("aaj bread 40", False), ("bread 40rs", False), ("bread |", False),
    ("bread hata do", True), ("bread bread", True), ("bread 40 nahi 45", True), ("vitamin bread b12", True)])
def test_whether_more_was_said_than_the_name(text, more):
    assert says_more("bread", text) is more


# What is asked, and what the answers do

def test_the_model_names_the_thing_before_it_picks_an_entry():
    assert list(ACTION_SCHEMA["properties"])[:3] == ["type", "said_item", "entry_id"]
    assert ACTION_SCHEMA["required"] == ["type", "said_item"]


def test_everything_about_the_names_is_asked_in_one_request_without_the_reply():
    sarvam, result = said("छाता हटा दो", delete("छाता"), same(1.0), entries=[entry("umbrella")])
    [(state, questions)] = sarvam.decided
    assert result.actions and questions.keys() == {"same_1", "other_1"} and "message" not in state
    assert '"छाता"' in questions["same_1"] and '"umbrella"' in questions["same_1"]
    assert '"छाता हटा दो"' in questions["other_1"] and '"umbrella"' in questions["other_1"]


@pytest.mark.parametrize("chances,saved", [
    (same(0.75), True), (same(0.74), False), (same(1.0, other=0.49), True), (same(1.0, other=0.5), False)])
def test_the_limits(chances, saved):
    rest = [] if saved else [delete("ब्रेड"), chances, ask("कौन सा?")]
    assert bool(said("ब्रेड हटा दो", delete("ब्रेड"), chances, *rest)[1].actions) is saved


@pytest.mark.parametrize("text", ["bread", "Bread", "aaj bread"])
def test_a_listed_name_alone_needs_no_check(text):
    sarvam, result = said(text, delete("bread"))
    assert result.actions and sarvam.decided == []


@pytest.mark.parametrize("text,name", [
    ("delete the bread", "the bread"), ("ब्रेड का खर्चा हटा दो", "ब्रेड का खर्चा"), ("bread hata do", "bread"), ("bread hata do", None),
    ("bread hata do", "ब्रेड"), ("breads hatao", "bread"), ("bread hata do |", None), ("bread | hata do", "bread")])
def test_a_plain_request_is_saved_with_one_chat_call_and_one_check(text, name):
    sarvam, result = said(text, delete(name), same(1.0))
    assert result.actions and (len(sarvam.asked), len(sarvam.decided)) == (1, 1)


ELSE = [("bread knife hata do", delete("bread")), ("bread knife hata do", delete("bread knife")),
        ("bread. knife hata do", delete("bread")), ("juice jo bread ke saath liya hata do", delete("bread")),
        ("bread ki dukaan se liya juice hata do", delete(None)), ("the juice I had with bread was 45, not 40", cost(None, 45)),
        ("doodh wali bread hatane ka chaku hata do", delete("bread")), ("juice hata do", delete("bread"))]


@pytest.mark.parametrize("text,reply", ELSE)
def test_something_other_than_the_entry_makes_the_model_look_again(text, reply):
    # The same reply again leads to a question, and never to a save.
    sarvam, result = said(text, reply, same(1.0, other=0.92), reply, same(1.0, other=0.92), ask(WHICH))
    assert (kind(result), result.which_entry) == ("question", True) and '"bread"' in sarvam.asked[1][-1]["content"]


@pytest.mark.parametrize("again,outcome", [
    ([not_found()], "not_found"), ([ask(WHICH)], "question"), ([delete("juice", 9), same(1.0)], "actions")])
def test_the_second_look_may_settle_it(again, outcome):
    _, result = said("juice hata do", delete("bread"), same(1.0, other=0.92), *again)
    assert (kind(result), result.which_entry) == (outcome, outcome == "question")


@pytest.mark.parametrize("text,reply", [
    ("bread hata do", delete("bread", 2)), ("delete the bread, not the bread knife", delete("bread", 2)),
    ("bread hata do", delete("bread knife", 1)), ("bread knife hata do", delete("breadknife", 1))])
def test_a_name_that_fits_another_entry_better_is_never_saved(text, reply):
    assert said(text, reply, reply, ask(WHICH), entries=[BREAD, KNIFE])[1].question == WHICH


def test_each_entry_is_checked_and_one_wrong_one_is_enough():
    both = done(*(dict(type="delete", entry_id=e.id, said_item=e.item) for e in (BREAD, MILK)))
    entries = [BREAD, MILK, RENT]
    sarvam, result = said("bread aur milk hatao", both, same(), entries=entries)
    assert len(result.actions) == 2 and sarvam.decided[0][1].keys() == {"other_1", "other_2", "also"}
    wrong = {**same(), "other_2": 0.9}
    assert said("bread aur milk powder hatao", both, wrong, both, wrong, ask(WHICH), entries=entries)[1].question == WHICH


def test_no_answer_is_a_doubt_and_costs_no_second_look():
    sarvam, result = said("bread hata do", delete("bread"), DOWN, ask(WHICH))
    assert result.question == WHICH and (len(sarvam.asked), len(sarvam.decided)) == (2, 1)


def test_a_reply_with_very_many_entries_is_asked_about_without_a_check():
    entries = [entry(f"thing{n}", n) for n in range(1, 50)]
    reply = done(*(dict(type="delete", entry_id=e.id, said_item=e.item) for e in entries[:45]))
    sarvam, result = said("sab hata do", reply, ask(WHICH), entries=entries)
    assert result.question == WHICH and not any("other_1" in asked for _, asked in sarvam.decided)


# Pointing

@pytest.mark.parametrize("text,entry_id,saved", [
    ("yaar 900 wala uda do", 9, True), ("yaar 40 wala uda do", 1, True), ("yaar woh wala uda do", 1, False)])
def test_without_a_name_the_amount_or_the_order_picks_the_entry(text, entry_id, saved):
    rest = [] if saved else [ask(WHICH)]
    sarvam, result = said(text, delete(None, entry_id), same(nameless=1), *rest)
    assert bool(result.actions) is saved and sarvam.decided[0][1].keys() == {"named"}


@pytest.mark.parametrize("named,saved", [(0.15, True), (0.16, False)])
def test_a_message_that_names_something_does_not_point(named, saved):
    rest = [] if saved else [cost(None, 950, 9), same(named=named), ask(WHICH)]
    chances = same(named=named)
    assert bool(said("the juice was 950, not 900", cost(None, 950, 9), chances, *rest)[1].actions) is saved


def test_a_pointer_given_as_a_name_points_at_once():
    sarvam, result = said("last wala hata do", delete("last wala", 9), same(nameless=1))
    assert result.actions and len(sarvam.asked) == len(sarvam.decided) == 1
    # But only to the entry that the order or an amount picks, and only while nothing is named.
    assert said("last wala hata do", delete("last wala", 1), same(nameless=1), ask(WHICH))[1].question == WHICH
    unsure = same(0.1, other=0.9, named=0.1)
    text = "last vaali cheez hata do"
    sarvam, result = said(text, delete("last vaali cheez", 9), unsure, ask(WHICH))
    assert result.question == WHICH
    sarvam, result = said("last entry hata do", delete("juice", 9), unsure, delete(None, 9))
    assert result.actions and "said_item" in sarvam.asked[1][-1]["content"]


def test_a_listed_name_or_one_nobody_said_never_points():
    chances = same(1.0, other=0.9, named=0.03)
    for name in ("bread", "breads", "तौलिया"):
        reply = delete(name, 9)
        entries = [BREAD, entry("rent", 9)]
        assert said("bread wala hata do", reply, chances, reply, chances, ask(WHICH), entries=entries)[1].question == WHICH


@pytest.mark.parametrize("nameless,saved", [(0, True), (1, False)])
def test_a_name_that_code_does_not_find_counts_only_if_something_is_named(nameless, saved):
    chances = same(1.0, nameless=nameless)
    reply = delete("bread")
    rest = [] if saved else [ask("कौन सा?")]
    sarvam, result = said("ब्रेड हटा दो", reply, chances, *rest)
    assert bool(result.actions) is saved and sarvam.decided[0][1].keys() == {"named", "other_1"}


# In a conversation

@pytest.mark.parametrize("first,question,text,reply", [
    ("bread knife galat hai", "Kitna tha?", "150", cost("bread", 150)),
    ("woh galat hai", "Bread knife kitne ka tha?", "150", cost(None, 150)),
    ("woh galat hai", "Kya bread knife hatana hai?", "haan", delete("bread"))])
def test_the_whole_conversation_is_checked(first, question, text, reply):
    chances = same(1.0, other=holding("read knife"))
    sarvam, result = said(text, reply, chances, reply, chances, ask(WHICH), talk=talk(first, question))
    assert result.question == WHICH
    assert all(words in sarvam.decided[0][1]["other_1"] for words in (first, question, text))


@pytest.mark.parametrize("first,question,text,reply", [
    ("bread galat hai", "Kitna tha?", "150", cost("bread", 150)), ("woh galat hai", "Kya bread hatana hai?", "haan", delete(None))])
def test_an_answer_about_the_entry_is_saved(first, question, text, reply):
    assert said(text, reply, same(1.0), talk=talk(first, question))[1].actions


# Not in the list

@pytest.mark.parametrize("text", ["juice hata do", "ब्रेड हटा दो"])
def test_not_found_stands_when_code_finds_no_listed_name(text):
    sarvam, result = said(text, not_found())
    assert result.not_found and len(sarvam.decided) == 1 and len(sarvam.asked) == 1


@pytest.mark.parametrize("other,denied", [(0.7, True), (0.69, False)])
def test_a_listed_name_that_was_said_is_not_denied_unless_something_else_is_meant(other, denied):
    rest = [] if denied else [not_found(), ask(WHICH)]
    sarvam, result = said("bread knife hata do", not_found(), same(other=other), *rest)
    assert result.not_found is denied and len(sarvam.decided) <= 2


@pytest.mark.parametrize("before", [[not_found(), DOWN, not_found()], [off_topic(), same(), not_found()]])
def test_a_listed_name_is_not_denied_without_an_answer_or_after_off_topic(before):
    assert said("bread hata do", *before, ask(WHICH))[1].question == WHICH


def test_the_second_look_at_not_found_may_find_the_entry():
    assert said("bread hata do", not_found(), same(), delete("bread"), same())[1].actions


# Off topic

@pytest.mark.parametrize("chance,looks", [(0.05, False), (0.2, False), (0.21, True)])
def test_off_topic_is_looked_at_again_when_an_entry_may_be_meant(chance, looks):
    sarvam, result = said("juice hata do", off_topic(), same(correction=chance), *([not_found()] if looks else []))
    assert result.not_found is looks and result.off_topic is not looks
    assert sarvam.decided[0][1].keys() == {"correction", "named"}


@pytest.mark.parametrize("before", [
    [off_topic(), same(correction=0.8)], [not_found()], [delete("juice"), same(0.1)], [delete("juice", 99), off_topic(), same()]])
def test_off_topic_after_a_correction_was_seen_means_not_in_the_list(before):
    assert kind(said("juice 45 tha, 40 nahi", *before, off_topic())[1]) == "not_found"


def test_off_topic_after_that_is_no_denial_of_a_listed_name():
    assert said("bread hata do", off_topic(), same(), off_topic(), ask(WHICH))[1].question == WHICH


def test_a_second_off_topic_stands_and_an_outage_changes_nothing():
    sarvam, result = said("yeh gaana hata do", off_topic(), same(correction=0.79), off_topic())
    assert result.off_topic and len(sarvam.decided) == 1
    assert said("yeh gaana hata do", off_topic(), DOWN)[1].off_topic


@pytest.mark.parametrize("chance,kept", [(0.2, False), (0.9, True)])
def test_a_question_after_the_look_at_off_topic_is_checked(chance, kept):
    _, result = said("yeh gaana hata do", off_topic(), same(), ask("Kaunsa gaana?"), same(about_expense=chance))
    assert (result.off_topic, bool(result.question)) == (not kept, kept)


# A removal never buys

@pytest.mark.parametrize("before", [
    [not_found()], [off_topic(), same()], [delete("juice", 99)], [delete("lassi"), same(0.0)], ['{"status":"not_found","q']])
@pytest.mark.parametrize("chance,saved", [(1.0, False), (0.21, False), (0.2, True)])
def test_a_removal_never_becomes_a_purchase(before, chance, saved):
    rest = [] if saved else [ask(WHICH)]
    result = said("juice 40 hata do", *before, add("juice", 40), same(correction=chance), *rest)[1]
    assert kind(result) == ("actions" if saved else "question")


def test_a_purchase_is_not_added_after_a_removal_without_an_answer():
    assert said("juice 40 hata do", not_found(), add("juice", 40), DOWN, ask(WHICH))[1].question == WHICH


@pytest.mark.parametrize("text", ["haan", "haan 40 wala"])
def test_yes_to_a_removal_does_not_buy_it_again(text):
    earlier = talk("juice 40 hata do", "Kya juice hatana hai?")
    assert said(text, add("juice", 40), same(), ask(WHICH), talk=earlier)[1].question == WHICH
    assert said(text, add("juice", 40), same(correction=0.1), talk=earlier)[1].actions


def test_the_price_as_an_answer_costs_no_check():
    sarvam, result = said("40", add("juice", 40), talk=talk("juice liya", "Kitna?"))
    assert result.actions and sarvam.decided == []


@pytest.mark.parametrize("chance,checked", [(0.2, False), (0.21, True), (None, False)])
def test_our_question_about_a_removal_is_remembered(store, chance, checked):
    # Without an answer it is not, or nothing could be bought in two turns during an outage.
    mine = store.create_visitor("hi-IN")[1]
    answer = DOWN if chance is None else same(about_expense=1.0, correction=chance)
    first = FakeSarvam(replies=[ask("Kaunsa juice?"), answer])
    assert handle(store, first, mine, "juice hata do", "hi-IN", "r1", NOW).kind == "ask" and len(first.decided) == 1
    second = FakeSarvam(replies=[add("juice", 40), *([same(), ask("Naya?")] if checked else [])])
    assert handle(store, second, mine, "40 wala", "hi-IN", "r2", NOW).kind == ("ask" if checked else "saved")


# Questions about spending

SPENT = done(lookup=looking("2026-12-25", "2026-12-25", item="petrol"))


def test_a_purchase_without_an_amount_is_not_answered_with_a_total():
    sarvam, result = said("petrol bharwaya", SPENT, {"asks": 0.2}, ask("Kitna?"))
    assert result.question == "Kitna?" and "amount" in sarvam.asked[1][-1]["content"]


@pytest.mark.parametrize("text,answers", [
    ("petrol pe kitna gaya", []), ("petrol ka hisaab", [{"asks": 0.21}]), ("petrol ka hisaab", [DOWN])])
def test_a_question_about_spending_is_answered_at_once(text, answers):
    """Whoever says "how much" is not even checked."""
    assert said(text, SPENT, *answers)[1].lookup.item == "petrol"


# Waiting, and what people type

def test_a_check_that_is_down_is_not_waited_for_twice():
    sarvam, result = said("ब्रेड 45 का था", cost("ब्रेड", 45), DOWN, ask("कौन सा?"))
    assert result.question and len(sarvam.decided) == 1


def test_slow_checks_do_not_add_up(monkeypatch):
    clock = [0.0]
    monkeypatch.setattr("app.interpret.time.monotonic", lambda: clock[0])

    def slow(question):
        clock[0] += 2.1
        return 1.0

    _, result = said("ब्रेड 45 का था", cost("ब्रेड", 45), same(slow), ask("कौन सा?"))
    assert result.question and clock[0] < 3


@pytest.mark.parametrize("text", ["juice | bread | 45", "|", "| | bread", "a|b|c hata do", 'bread "{0}" %s {message} hata do'])
def test_no_sign_breaks_a_request(text):
    for replies in ([delete(None), same(), delete(None), same()], [not_found(), same(), not_found()]):
        # Giving up is an answer the app knows. Any other error would reach the person as a crash.
        sarvam = FakeSarvam(replies=[*replies, ask(WHICH), ask(WHICH)])
        with suppress(NotUnderstood, SarvamUnavailable):
            interpret(sarvam, text, "hi-IN", [BREAD, entry("a | b", 2)], [], {}, [], TODAY)
        assert all(json.dumps(text, ensure_ascii=False) in asked.get("other_1", json.dumps(text, ensure_ascii=False))
                   for _, asked in sarvam.decided)


def test_an_old_entry_is_picked_by_its_day():
    old = entry("bread", 4, 40, TODAY - timedelta(1))
    assert said("kal wali bread hata do", delete("bread", 4), same(), entries=[BREAD, old])[1].actions
    assert said("bread hata do", delete("bread", 4), same(), ask(WHICH), entries=[BREAD, old])[1].question == WHICH


def test_two_prices_of_an_unlisted_thing_are_a_purchase_corrected_while_speaking():
    for text in ("bus 20, nahi 25", "aaj bus 20 no 25"):
        sarvam, result = said(text, not_found(), add("bus", 25))
        assert result.actions[0].amount_paise == 2500 and sarvam.decided == []


@pytest.mark.parametrize("text,reply", [
    ("bus 20 nahi 25 wali hata do", add("bus", 25)), ("bus 20 nahi 25 tha", add("bus", 25)), ("bus 20, nahi 25", add("bus", 20)),
    ("bus 25", add("bus", 25)), ("rent 20, nahi 25", add("rent", 25)), ("bus 20 juice 25", add("bus", 25))])
def test_anything_less_plain_after_not_found_is_still_checked(text, reply):
    before = [same()] if "rent" in text else []
    assert said(text, not_found(), *before, reply, same(correction=0.94), ask(WHICH))[1].question == WHICH


# A doubt about the name counts even when the message seems to name nothing

@pytest.mark.parametrize("text,reply", [
    ("the towel was 45, not 35", cost("soap", 45)), ("gamla hata do", delete("shoes", 4))])
@pytest.mark.parametrize("chances", [same(1.0, other=0.92, named=0.03), same(1.0, other=0.5, named=0.0)])
def test_something_else_is_never_taken_for_pointing(text, reply, chances):
    entries = [entry("soap", 1, 35), entry("shoes", 4, 900)]
    assert said(text, reply, chances, reply, chances, ask(WHICH), entries=entries)[1].question == WHICH


def test_a_name_that_is_not_the_entrys_is_never_taken_for_pointing():
    reply, chances = cost("तौलिया", 45), same(0.1, other=0.3, named=0.03)
    assert said("the towel was 45, not 40", reply, chances, reply, chances, ask(WHICH))[1].question == WHICH


# Guards that were tested before the questions were rebuilt

def test_a_purchase_and_a_removal_after_a_missed_removal_are_asked_about():
    both = done(dict(type="add", item="juice", amount=40), dict(type="delete", entry_id=1, said_item="bread"))
    _, result = said("juice 40 aur bread hata do", not_found(), same(), both, same(), ask(WHICH))
    assert result.question == WHICH


def test_a_second_look_at_off_topic_may_find_the_entry():
    assert said("bread hata do", off_topic(), same(), delete("bread"), same())[1].actions[0].entry_id == 1


@pytest.mark.parametrize("other,denied", [(0.95, True), (0.1, False)])
def test_a_word_that_only_starts_like_a_listed_name_rests_on_the_check(other, denied):
    rest = [] if denied else [not_found(), ask(WHICH)]
    assert said("chairs hata do", not_found(), same(other=other), *rest, entries=[entry("chair")])[1].not_found is denied


def test_an_answer_after_we_asked_which_entry_does_not_buy(store):
    # Asked during an outage, so only the kind of our question tells that the answer may be about a removal.
    mine = store.create_visitor("hi-IN")[1]
    handle(store, FakeSarvam(replies=[add("bread", 40)]), mine, "bread 40", "hi-IN", "r0", NOW)
    [bread] = store.entries(mine, TODAY)
    first = FakeSarvam(replies=[delete("bread", bread.id), DOWN, ask(WHICH)])
    assert handle(store, first, mine, "bread hata do", "hi-IN", "r1", NOW).kind == "ask"
    second = FakeSarvam(replies=[add("juice", 50), same(), ask("Naya?")])
    assert handle(store, second, mine, "50 wala", "hi-IN", "r2", NOW).question == "Naya?"


def test_a_talk_about_a_removal_stays_one(store):
    mine = store.create_visitor("hi-IN")[1]
    first = FakeSarvam(replies=[ask("Kaunsa juice?"), same(about_expense=1)])
    second = FakeSarvam(replies=[ask("Kitne wala?"), same(about_expense=1, correction=0)])
    third = FakeSarvam(replies=[add("juice", 50), same(), ask("Naya?")])
    turns = [(first, "juice hata do"), (second, "chhota wala"), (third, "50 wala")]
    results = [handle(store, sarvam, mine, text, "hi-IN", f"r{n}", NOW) for n, (sarvam, text) in enumerate(turns)]
    assert [result.question for result in results] == ["Kaunsa juice?", "Kitne wala?", "Naya?"]
