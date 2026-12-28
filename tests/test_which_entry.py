"""Changes and deletes reach only the entry the person meant."""
from dataclasses import replace
from datetime import date

import pytest

from app.interpret import NotUnderstood, interpret
from app.sarvam import SarvamUnavailable
from app.store import Entry
from tests.fakes import FakeSarvam, ask, done, not_found, same

TODAY, YESTERDAY = date(2026, 12, 25), date(2026, 12, 24)
CHAI = Entry(1, 1, "chai", 4000, "chai_snacks", TODAY, False, 1)
OLD_AUTO = Entry(4, 1, "Auto", 9000, "local_travel", YESTERDAY, False, 1)
AUTO = Entry(7, 1, "auto", 12000, "local_travel", TODAY, False, 1)
PETROL = Entry(9, 1, "petrol", 50000, "fuel", TODAY, False, 1)
WHICH = "Aaj wala ya kal wala?"
WHICH_ONE = "कौन सा?"


def said(text, *replies, entries=(CHAI,), talk=()):
    """Runs one sentence. Every reply prepared must be used, but chances only if a check was needed."""
    sarvam = FakeSarvam(replies=list(replies))
    result = interpret(sarvam, text, "hi-IN", list(entries), [], {}, list(talk), TODAY)
    assert [reply for reply in sarvam.replies if not isinstance(reply, dict)] == []
    return sarvam, result


def twins(text, reply, *rest, talk=()):
    """Two entries called auto, for a sentence that clearly means that name."""
    return said(text, reply, *(rest if rest and isinstance(rest[0], dict) else (same(True), *rest)),
                entries=(AUTO, OLD_AUTO), talk=talk)


def delete(*entry_ids, said=None):
    """A reply that removes entries. said is what the person called them, one name for each entry or one for all."""
    things = said if isinstance(said, tuple) else (said,) * len(entry_ids)
    return done(*[dict(type="delete", entry_id=entry_id, said_item=thing)
                  for entry_id, thing in zip(entry_ids, things, strict=True)])


def cost(entry_id, amount, said=None):
    return done(dict(type="change", entry_id=entry_id, amount=amount, said_item=said))


def asked(question, *earlier):
    return [*({"role": "user", "content": text} for text in earlier), {"role": "assistant", "content": question}]


@pytest.mark.parametrize("text,reply", [
    ("juice hata do", delete(1, said="juice")), ("juice 40 nahi, 50 ka tha", cost(1, 50, "juice")),
    ("juice kal ka tha", done(dict(type="change", entry_id=1, date="2026-12-24", said_item="juice"))),
    ("juice Goa mein daalo", done(dict(type="change", entry_id=1, category="Goa", user_named_category=True,
                                       said_item="juice"))),
    ("juice 50 ka tha", done(dict(type="change", entry_id=1, item="juice", amount=50, said_item="juice")))])
def test_a_different_thing_is_never_changed_or_deleted(text, reply):
    _, result = said(text, reply, same(False), not_found())
    assert result.not_found and result.actions == []
    assert said(text, reply, same(0.5), reply, same(0.5), ask("Kaunsa?"))[1].question == "Kaunsa?"


@pytest.mark.parametrize("text,reply", [("चाय हटा दो", delete(1, said="चाय")), ("चाय 40 नहीं, 50 की थी", cost(1, 50, "चाय"))])
def test_the_same_thing_in_another_script_is_accepted(text, reply):
    _, result = said(text, reply, same(True))
    assert result.actions[0].entry_id == 1


@pytest.mark.parametrize("text,reply", [
    ("Chai", delete(1, said="Chai")), ("chai 40, 50", cost(1, 50, "chai")), ("aaj chai 40, 50", cost(1, 50, "chai"))])
def test_a_listed_name_said_by_itself_needs_no_check(text, reply):
    sarvam, result = said(text, reply)
    assert result.actions[0].entry_id == 1 and sarvam.decided == []


@pytest.mark.parametrize("chance,saved", [(0.0, True), (0.49, True), (0.5, False), (1.0, False)])
@pytest.mark.parametrize("text,reply", [
    ("chai wali hata do", delete(1, said="chai")), ("chai wali 40 nahi 45", cost(1, 45, "chai")),
    ("chai ko Goa mein daalo", done(dict(type="change", entry_id=1, category="Goa", user_named_category=True,
                                         said_item="chai")))])
def test_a_listed_name_is_doubted_only_when_something_else_is_meant(text, reply, chance, saved):
    sarvam, result = said(text, reply, same(0.0, other=chance), *([] if saved else [ask("Kaunsa?")]))
    assert (bool(result.actions), result.question) == (saved, None if saved else "Kaunsa?")
    assert {key.split("_")[0] for key in sarvam.decided[0][1]} == {"other"}


def test_a_clear_no_about_a_name_said_is_not_excused_by_pointing_at_it():
    replies = delete(9, 1, said=("petrol pump snacks", "चाय")), same(0.0, True, nameless=True), ask(WHICH_ONE)
    sarvam, result = said("petrol pump snacks और चाय हटा दो", *replies, entries=(CHAI, PETROL))
    assert result.question == WHICH_ONE and len(sarvam.asked) == 2


def test_all_entries_are_checked_in_one_call_whether_named_or_not():
    reply = delete(1, 9, said=("chai", "tel"))
    sarvam, result = said("chai aur tel hata do", reply, same(0.5, 0.8), entries=(CHAI, PETROL))
    assert len(result.actions) == 2 and len(sarvam.decided) == 1
    assert sarvam.decided[0][1].keys() == {"other_1", "same_2", "other_2", "also"}


def test_new_expenses_are_never_checked():
    sarvam, _ = said("chai 40", done(dict(type="add", item="chai", amount=40)))
    assert sarvam.decided == []


def test_the_check_sees_the_names_and_then_the_sentence_but_never_the_reply():
    sarvam, _ = said("टी 50 की थी", cost(1, 50, "टी"), same(True))
    [(names, compared), (state, questions)] = sarvam.decided
    assert "message" not in names and '"chai"' in compared["same_1"] and '"टी"' in compared["same_1"]
    assert state == {"message": "टी 50 की थी"} and questions.keys() == {"correction"} and len(sarvam.asked) == 1


@pytest.mark.parametrize("chance,saved", [(0.75, True), (0.74, False), (0.5, False), (0.21, False)])
@pytest.mark.parametrize("text,entry,reply", [
    ("டீசல் 500 இல்ல, 550", PETROL, cost(9, 550, "டீசல்")), ("દહીં 40 નહીં, 50", CHAI, cost(1, 50, "દહીં"))])
def test_anything_but_a_clear_yes_is_asked_about(text, entry, reply, chance, saved):
    rest = [] if saved else [ask(WHICH_ONE)]
    _, result = said(text, reply, same(chance), *rest, entries=(entry,))
    assert (bool(result.actions), result.question) == (saved, None if saved else WHICH_ONE)


@pytest.mark.parametrize("text,reply", [("चाय हटा दो", delete(1, said="चाय")), ("चाय 50 की थी", cost(1, 50, "चाय"))])
def test_nothing_is_changed_while_the_check_is_unavailable(text, reply):
    for error in (SarvamUnavailable("down"), SarvamUnavailable("busy", retryable=True)):
        sarvam, result = said(text, reply, error, ask(WHICH_ONE))
        assert result.question == WHICH_ONE and sarvam.decided


@pytest.mark.parametrize("text,entry,reply", [
    ("yaar 120 नहीं, 110 था", AUTO, cost(7, 110)), ("yaar 500 wala uda do", PETROL, delete(9))])
@pytest.mark.parametrize("chance,saved", [(0.86, True), (0.84, False)])
def test_only_a_sentence_that_names_nothing_may_point_by_an_amount(text, entry, reply, chance, saved):
    rest = [] if saved else [ask(WHICH_ONE)]
    _, result = said(text, reply, same(0.4, nameless=chance), *rest, entries=(entry,))
    assert bool(result.actions) is saved


DOWN = SarvamUnavailable("down")


@pytest.mark.parametrize("question,text", [
    ("Kya chai hatani hai?", "haan"), ("Kya chai 40 wali?", "haan ji"), ("Kaunsa kharcha?", "haan"),
    ("Chai ya petrol?", "haan"), ("Kya chai hatani hai?", "chai patti")])
@pytest.mark.parametrize("name", [None, "chai"])
def test_no_answer_is_enough_while_the_check_is_unavailable(question, text, name):
    reply = delete(1, said="chai patti" if "patti" in text else name)
    _, result = said(text, reply, DOWN, ask("Kaunsa?"), entries=(CHAI, PETROL), talk=asked(question, "chai hata do"))
    assert result.question == "Kaunsa?"


def test_in_a_conversation_the_last_sentence_is_checked_too():
    talk = asked("Kitna tha?", "chai galat hai")
    sarvam, result = said("chhodo, juice hata do", delete(1, said="juice"), same(False, other=1), not_found(), talk=talk)
    assert result.not_found
    sarvam, _ = said("chhodo, juice 50", cost(1, 50, "chai"), same(other=1), ask(WHICH_ONE), talk=talk)
    assert '"chai galat hai / Kitna tha? / chhodo, juice 50"' in sarvam.decided[0][1]["other_1"]


@pytest.mark.parametrize("earlier,flag,saved", [("चाय गलत है", True, True), ("juice galat hai", False, False)])
def test_a_bare_answer_is_about_what_the_conversation_was_about(earlier, flag, saved):
    rest = [] if saved else [ask("Kaunsa?")]
    reply = cost(1, 50, earlier.split()[0])
    _, result = said("50", reply, same(flag, nameless=True), *rest, talk=asked("Kitna tha?", earlier))
    assert bool(result.actions) is saved


def test_agreeing_to_a_question_that_names_the_entry_is_enough():
    _, result = said("haan", delete(1), same(False, nameless=True), talk=asked("Kya chai hatani hai?", "woh hata do"))
    assert result.actions[0].type == "delete"


def test_several_entries_are_checked_in_one_question():
    entries = (CHAI, PETROL)
    sarvam, result = said("टी और तेल हटा दो", delete(1, 9, said=("टी", "तेल")), same(True, True), entries=entries)
    assert len(result.actions) == 2
    questions = sarvam.decided[0][1]
    assert '"chai"' in questions["same_1"] and '"petrol"' in questions["same_2"]
    reply = delete(1, 9, said=("चाय", "जूस"))
    _, result = said("चाय और जूस हटा दो", reply, same(True, False), ask(WHICH_ONE), entries=entries)
    assert result.question == WHICH_ONE


LIST = (PETROL, AUTO, OLD_AUTO, CHAI)


@pytest.mark.parametrize("text,reply,entry_id", [
    ("last wala hata do", delete(9), 9), ("yeh galat hai, 550 tha", cost(9, 550), 9),
    ("40 wala hata do", delete(1), 1), ("woh 40 wala 45 ka tha", cost(1, 45), 1), ("kal wala hata do", delete(4), 4)])
def test_a_pure_reference_works_when_code_can_settle_it(text, reply, entry_id):
    _, result = said(text, reply, same(False, nameless=True), entries=LIST)
    assert result.actions[0].entry_id == entry_id


@pytest.mark.parametrize("text,reply", [
    ("woh wala hata do", delete(1)), ("90 wala hata do", delete(9)), ("75 wala hata do", delete(9)),
    ("kal wala hata do", delete(9)), ("aaj wala hata do", delete(9)), ("sab hata do", delete(9, 7, 4, 1))])
def test_a_pure_reference_that_code_cannot_settle_is_asked_about(text, reply):
    _, result = said(text, reply, same(*[False] * 4, nameless=True), ask("Kaunsa?"), entries=LIST)
    assert result.question == "Kaunsa?"


def test_the_latest_entry_does_not_settle_an_answer_in_a_conversation():
    talk = asked("Kitna tha?", "juice galat hai")
    _, result = said("550", cost(9, 550, "juice"), same(False, nameless=True), ask("Kaunsa?"), entries=LIST, talk=talk)
    assert result.question == "Kaunsa?"


@pytest.mark.parametrize("text,reply", [
    ("auto hata do", delete(7, said="auto")), ("auto hata do", delete(7, 4, said="auto")),
    ("kal wala auto hata do", delete(7, said="auto")), ("90 wala auto hata do", delete(7, said="auto"))])
def test_a_shared_name_alone_is_asked_about(text, reply):
    sarvam, result = twins(text, reply, ask(WHICH))
    assert (result.question, result.actions) == (WHICH, [])
    order = sarvam.asked[1][-1]["content"]
    assert '"id": 4' in order and '"id": 7' in order


@pytest.mark.parametrize("text,reply", [
    ("auto 120 alla, 140 aanu", cost(7, 140, "auto")), ("90 wali auto hata do", delete(4, said="auto")),
    ("kal wala auto delete kar do", delete(4, said="auto")), ("आज वाला auto हटा दो", delete(7, said="auto")),
    ("auto 90 nahi, 120 tha", cost(4, 120, "auto"))])
def test_a_spoken_amount_or_day_picks_one_of_a_shared_name(text, reply):
    _, result = twins(text, reply)
    assert result.actions


@pytest.mark.parametrize("text,entry_id", [
    ("aajker auto hata do", 7), ("আজকের auto", 7), ("kalker auto", 4), ("গতকালের auto", 4),
    ("कालचा auto", 4), ("आजची auto", 7), ("நேற்றைய auto", 4), ("నిన్నటి auto", 4),
    ("ಇವತ್ತಿನ auto", 7), ("ഇന്നലത്തെ auto", 4), ("ગઈકાલનો auto", 4), ("ଆଜିର auto", 7)])
def test_of_today_and_of_yesterday_name_a_day(text, entry_id):
    assert twins(text, delete(entry_id, said="auto"))[1].actions


@pytest.mark.parametrize("question", [WHICH, "120 wala ya 90 wala?", "आज वाला या कल वाला?"])
def test_an_answer_to_which_one_is_not_asked_again(question):
    _, result = twins("doosra wala", delete(4, said="auto"), same(True, nameless=True), talk=asked(question, "auto hata do"))
    assert result.actions[0].entry_id == 4


def test_an_answer_that_points_to_the_other_one_is_asked_about():
    _, result = twins("kal wala auto", delete(7, said="auto"), ask(WHICH), talk=asked(WHICH, "auto hata do"))
    assert result.question == WHICH


def test_shared_names_are_still_asked_about_after_another_question():
    _, result = twins("auto 150", cost(7, 150, "auto"), ask(WHICH), talk=asked("Kitna tha?", "auto galat hai"))
    assert result.question == WHICH


def test_amounts_from_earlier_turns_pick_the_entry():
    _, result = twins("auto 100", cost(4, 100, "auto"), talk=asked("Kitna tha?", "90 wali auto galat hai"))
    assert result.actions[0].entry_id == 4


def test_a_question_that_never_comes_means_nothing_is_saved():
    with pytest.raises(NotUnderstood):
        twins("auto hata do", *[delete(7, said="auto")] * 3)


@pytest.mark.parametrize("second", [
    delete(1, said="chai"), cost(9, 50, "chai"), done(dict(type="add", item="chai", amount=50)),
    done(lookup=dict(start="2026-12-25", end="2026-12-25"))])
def test_a_second_look_may_not_move_to_another_target(second):
    _, result = said("chai 40 nahi, 50 thi, 60", cost(1, 50, "chai"), second, ask("Kaunsa?"), entries=LIST)
    assert result.question == "Kaunsa?"


def test_agreeing_to_a_question_about_the_amount_is_enough():
    _, result = said("haan", delete(1), same(False, nameless=True), entries=LIST, talk=asked("40 wala?", "woh hata do"))
    assert result.actions[0].entry_id == 1


@pytest.mark.parametrize("text", ["chai 50 ki thi", "chai chaliz nahi, 50 thi"])
def test_a_new_amount_without_the_old_one_must_be_a_correction(text):
    sarvam, result = said(text, cost(1, 50, "chai"), same(True))
    assert result.actions[0].amount_paise == 5000
    assert sarvam.decided[-1][1].keys() == {"correction"}


@pytest.mark.parametrize("text,answer", [
    ("chai 50 ki pi", same(True, correction=False)), ("चाय 50 की पी", same(True, correction=False)),
    ("chai 50 ki pi", same(True, correction=0.29))])
def test_a_new_purchase_never_changes_an_old_entry(text, answer):
    sarvam, result = said(text, cost(1, 50, text.split()[0]), answer, ask("नया खर्चा?"))
    assert result.question == "नया खर्चा?"
    assert "new expense" in sarvam.asked[1][-1]["content"]


def test_a_new_amount_in_a_conversation_answers_our_question():
    _, result = said("chai 50", cost(1, 50, "chai"), same(), talk=asked("Kitna tha?", "chai galat hai"))
    assert result.actions[0].amount_paise == 5000


@pytest.mark.parametrize("text,reply", [
    ("kal wali chai hata do", delete(1, said="chai")), ("kal chai 45 thi, 50 nahi", cost(1, 45, "chai"))])
def test_an_entry_from_another_day_than_the_one_said_is_asked_about(text, reply):
    assert said(text, reply, same(True), ask("Kaunsa?"))[1].question == "Kaunsa?"


def test_an_entry_may_be_moved_to_the_day_said():
    _, result = said("chai kal ki thi", done(dict(type="change", entry_id=1, date="2026-12-24", said_item="chai")),
                     same(True))
    assert result.actions[0].day == YESTERDAY


@pytest.mark.parametrize("text,reply,answer", [
    ("पेट्रोल 500 नहीं, 550 का था", cost(9, 550, "पेट्रोल"), same(True)),
    ("चाय और petrol हटा दो", delete(1, 9, said=("चाय", "petrol")), same(True, True)),
    ("ಚಹಾ ಖರ್ಚು ತೆಗೆದುಬಿಡಿ", delete(1, said="ಚಹಾ"), same(True, nameless=True))])
def test_a_true_match_in_another_script_is_not_blocked(text, reply, answer):
    assert said(text, reply, answer, entries=(CHAI, PETROL))[1].actions


def test_an_entry_of_another_day_is_not_picked_by_its_amount():
    reply = cost(1, 50, "chai")
    entries = (replace(CHAI, day=YESTERDAY), replace(CHAI, id=2, amount_paise=9000))
    assert said("aaj chai 40 nahi 50", reply, ask("Kaunsi?"), entries=entries)[1].question == "Kaunsi?"
    assert said("aaj chai 40 nahi 50", reply, entries=entries[:1])[1].actions


@pytest.mark.parametrize("question", [
    "ಎಂಟ್ರಿ 7?", "ಎಂಟ್ರಿ ೭?", "7 number wala?", "Entry 7 hataun?", "entry no. 7?", "Auto #7?", "एंट्री नंबर 7?",
    "ஐடி 7?", "எண்ட்ரி (7) வேண்டுமா?"])
def test_a_question_may_not_show_an_entry_id(question):
    _, result = said("auto hata do", ask(question), ask(WHICH), entries=(AUTO, OLD_AUTO))
    assert result.question == WHICH


@pytest.mark.parametrize("question", [
    "Aapke 7 auto hain, kaunsa?", "7 December wala?", "₹7 wala?", "7 entries hain, kaunsi?", "November 7 wala?",
    "எண்ணெய் 7 வாங்கினீர்களா?", "Entry 40 wali?"])
def test_an_ordinary_number_in_a_question_may_equal_an_id(question):
    assert said("auto hata do", ask(question), entries=(AUTO, OLD_AUTO))[1].question == question


@pytest.mark.parametrize("text,reply", [
    ("chai hata do aur petrol 600 ka kar do", done(dict(type="delete", entry_id=1, said_item="chai"),
                                                   dict(type="change", entry_id=9, said_item="petrol", amount=600))),
    ("fix two things: the chai was three hundred and twenty and the petrol was 399",
     done(dict(type="change", entry_id=1, said_item="chai", amount=320), dict(type="change", entry_id=9, said_item="petrol", amount=399)))])
def test_two_instructions_are_each_checked_in_their_own_part(text, reply):
    """Seen live: beside the other instruction, each entry looked as if something else was meant."""
    sarvam, result = said(text, reply, dict(other_1=.1, other_2=.1, also=.1), dict(correction=.95), entries=(CHAI, PETROL))
    asked_about = sarvam.decided[0][1]
    assert "petrol" not in asked_about["other_1"].casefold() and "chai" not in asked_about["other_2"].casefold()
    assert len(result.actions) == 2


@pytest.mark.parametrize("text", ["remove the chai and petrol cans", "chai and petrol money box, remove it"])
def test_words_that_belong_to_both_are_not_taken_from_one(text):
    sarvam, result = said(text, delete(1, 9, said=("chai", "petrol")), dict(other_1=.9, other_2=.9, also=.1),
                          delete(1, 9, said=("chai", "petrol")), dict(other_1=.9, other_2=.9, also=.1), ask(WHICH_ONE),
                          entries=(CHAI, PETROL))
    assert "cans" in sarvam.decided[0][1]["other_1"] or "box" in sarvam.decided[0][1]["other_1"]
    assert result.question and not result.actions


def test_a_new_amount_for_the_last_one_is_no_new_expense():
    """Seen live in Odia: the check was sure of the newest entry and then doubted that anything was corrected."""
    sarvam, result = said("aakhri wala 130 kar do", cost(1, 130), dict(named=.03, newest=.93))
    assert [(a.entry_id, a.amount_paise) for a in result.actions] == [(1, 13000)] and len(sarvam.decided) == 1
