import json
from datetime import date

import pytest

from app.interpret import SCHEMA, Lookup, NotUnderstood, interpret
from app.sarvam import SarvamUnavailable
from app.store import Entry
from tests.fakes import CHAI, FakeSarvam, ask, done, looking

TODAY = date(2026, 12, 25)
AUTO = Entry(7, 1, "auto", 12000, "local_travel", TODAY, False, 1)


def run(sarvam, text="chai 40", talk=()):
    return interpret(sarvam, text, "hi-IN", [AUTO], ["Goa trip"], {"auto": "Goa trip"}, list(talk), TODAY)


def test_done_ignores_stray_question():
    reply = {**json.loads(done(CHAI)), "question": "sure?"}
    result = run(FakeSarvam(replies=[json.dumps(reply)]))
    assert result.question is None and result.actions[0].amount_paise == 4000


def test_ask_ignores_stray_actions():
    reply = {**json.loads(done(CHAI)), "status": "ask", "question": "Kitna?"}
    result = run(FakeSarvam(replies=[json.dumps(reply)]))
    assert (result.question, result.actions) == ("Kitna?", [])


@pytest.mark.parametrize("question", ["Auto (id:7) hataun?", "Auto id 7?", ""])
def test_bad_question_is_retried(question):
    sarvam = FakeSarvam(replies=[ask(question), ask("Aaj wala?")])
    assert run(sarvam).question == "Aaj wala?"
    assert len(sarvam.asked) == 2


def test_invalid_twice_gives_up():
    with pytest.raises(NotUnderstood):
        run(FakeSarvam(replies=["{oops", done(dict(type="delete", entry_id=99))]))


def test_no_actions_is_not_done():
    with pytest.raises(NotUnderstood):
        run(FakeSarvam(replies=[done(), done()]))


def changed(change, text="auto 150 tha"):
    """A change may be looked at twice, so the model is heard twice."""
    return run(FakeSarvam(replies=[done(change)] * 2), text=text).actions[0]


def test_field_name_as_item_is_dropped():
    assert changed(dict(type="change", entry_id=7, item="amount", amount=150)).item is None


def test_user_correction_beats_the_model():
    add = dict(type="add", item="Auto", amount=90, category="local_travel")
    assert run(FakeSarvam(replies=[done(add)]), text="auto 90").actions[0].category == "Goa trip"
    named = {**add, "category": "fuel", "user_named_category": True}
    assert run(FakeSarvam(replies=[done(named)]), text="auto 90").actions[0].category == "fuel"


def test_talk_comes_before_the_new_sentence():
    sarvam = FakeSarvam(replies=[done(CHAI)] * 2)
    run(sarvam, "kal wala", talk=[{"role": "user", "content": "auto hata do"}])
    assert [m["content"] for m in sarvam.asked[0][1:]] == ["auto hata do", "kal wala"]


WEEK = looking("2026-12-21", "2026-12-25")


def found(**changes):
    return run(FakeSarvam(replies=[done(lookup={**WEEK, **changes})])).lookup


def test_lookup_alone_is_valid():
    result = run(FakeSarvam(replies=[done(lookup=WEEK)]))
    assert result.lookup == Lookup(date(2026, 12, 21), TODAY, None, None)
    assert (result.actions, result.question) == ([], None)


def test_actions_and_lookup_are_both_returned():
    result = run(FakeSarvam(replies=[done(CHAI, lookup=WEEK)]))
    assert result.actions[0].item == "chai" and result.lookup.end == TODAY


def test_ask_drops_lookup():
    reply = {**json.loads(done(lookup=WEEK)), "status": "ask", "question": "Kitna?"}
    assert run(FakeSarvam(replies=[json.dumps(reply)])).lookup is None


@pytest.mark.parametrize("changes", [
    {"start": "2026-12-25", "end": "2026-12-21"}, {"start": "last week"}, {"end": None},
    {"start": "2026-12-26", "end": "2026-12-31"}])
def test_bad_lookup_range_is_retried(changes):
    sarvam = FakeSarvam(replies=[done(lookup={**WEEK, **changes}), done(lookup=WEEK)])
    assert run(sarvam).lookup.start == date(2026, 12, 21)
    assert len(sarvam.asked) == 2


def test_lookup_end_is_cut_to_today():
    assert found(end="2026-12-31").end == TODAY


@pytest.mark.parametrize("given,expected", [
    ("fuel", "fuel"), ("goa TRIP", "Goa trip"), ("spaceships", None), (None, None)])
def test_lookup_category(given, expected):
    assert found(category=given).category == expected


@pytest.mark.parametrize("given,expected", [("  masala   chai ", "masala chai"), ("Amount", None), ("", None)])
def test_lookup_item(given, expected):
    assert found(item=given).item == expected


@pytest.mark.parametrize("reply", [
    "[]", "null", None, json.dumps({"status": "maybe"}),
    json.dumps({"status": "done", "actions": "chai", "lookup": None}),
    json.dumps({"status": "done", "actions": ["chai"], "lookup": None}),
    json.dumps({"status": "done", "actions": [], "lookup": "week"}),
    json.dumps({"status": "ask", "question": 5}),
    done(dict(type="delete", entry_id=[7])), done(dict(type="add", item="amount", amount=40))])
def test_wrong_types_are_not_understood(reply):
    with pytest.raises(NotUnderstood):
        run(FakeSarvam(replies=[reply, reply]))


@pytest.mark.parametrize("question", ["entry_id 7 hataun?", "Auto ID: 7?", "   ", "(Id 12) wala?"])
def test_more_id_questions_are_bad(question):
    with pytest.raises(NotUnderstood):
        run(FakeSarvam(replies=[ask(question), ask(question)]))


def test_words_containing_id_are_fine():
    assert run(FakeSarvam(replies=[ask("You paid 40 for which one?")])).question


def test_retry_tells_the_model_why_without_changing_the_first_messages():
    sarvam = FakeSarvam(replies=["{oops", done(CHAI)])
    run(sarvam)
    first, second = sarvam.asked
    assert second[:len(first)] == first and len(second) == len(first) + 2
    assert second[len(first)] == {"role": "assistant", "content": "{oops"}


def test_sarvam_failure_is_not_swallowed():
    with pytest.raises(SarvamUnavailable):
        run(FakeSarvam(fail=True))


def test_learned_category_does_not_apply_to_changes():
    change = dict(type="change", entry_id=7, amount=150)
    action = changed(change)
    assert (action.category, action.by_user) == (None, False)


@pytest.mark.parametrize("item", [None, "Auto"])
def test_change_keeps_category_unless_named_or_item_changes(item):
    change = dict(type="change", entry_id=7, item=item, amount=150, category="fuel")
    assert changed(change).category is None


def test_change_may_recategorise():
    named = dict(type="change", entry_id=7, category="Shaadi", user_named_category=True)
    action = changed(named, "auto shaadi mein daalo")
    assert (action.category, action.by_user) == ("Shaadi", True)
    renamed = dict(type="change", entry_id=7, item="petrol", category="fuel")
    assert changed(renamed, "woh petrol tha").category == "fuel"


def test_model_is_told_the_context():
    sarvam = FakeSarvam(replies=[done(CHAI)])
    run(sarvam)
    system = sarvam.asked[0][0]
    assert system["role"] == "system"
    for part in ("2026-12-25", "Friday", "2026-12-24", "2026-12-21", "2026-12-01", "Hindi",
                 "Goa trip", '"id": 7', "local_travel"):
        assert part in system["content"], part


def test_giving_up_says_why_without_the_words():
    with pytest.raises(NotUnderstood, match="unknown entry"):
        run(FakeSarvam(replies=[done(dict(type="delete", entry_id=99))] * 2), text="private words")


def test_reply_shape_requires_the_top_fields_but_lets_actions_be_short():
    assert SCHEMA["required"] == ["status", "question", "lookup", "actions"]
    assert SCHEMA["properties"]["actions"]["items"]["required"] == ["type"]


def test_short_actions_are_accepted():
    reply = {"status": "done", "question": None, "lookup": None, "actions": [{"type": "delete", "entry_id": 7}]}
    assert run(FakeSarvam(replies=[json.dumps(reply)]), text="auto hata do").actions[0].type == "delete"


OLD_AUTO = Entry(4, 1, "Auto", 9000, "local_travel", date(2026, 12, 24), False, 1)


def twins(*replies, text="auto hata do", talk=()):
    sarvam = FakeSarvam(replies=list(replies))
    return sarvam, interpret(sarvam, text, "hi-IN", [AUTO, OLD_AUTO], [], {}, list(talk), TODAY)


def delete(entry_id):
    return done(dict(type="delete", entry_id=entry_id))


def retotal(entry_id, amount):
    return done(dict(type="change", entry_id=entry_id, amount=amount))


WHICH = "Aaj wala ya kal wala?"


def test_delete_among_same_named_entries_is_looked_at_again():
    sarvam, result = twins(delete(7), ask(WHICH))
    assert (result.question, result.actions) == (WHICH, [])
    check = sarvam.asked[1][-1]["content"]
    assert '"id": 4' in check and "2026-12-25" in check and "2026-12-24" in check


def test_second_look_keeping_the_same_target_is_accepted():
    sarvam, result = twins(delete(4), delete(4))
    assert result.actions[0].entry_id == 4 and len(sarvam.asked) == 2


def test_second_look_does_not_use_up_the_retry():
    sarvam, result = twins(delete(7), "{oops", delete(7))
    assert result.actions[0].entry_id == 7 and len(sarvam.asked) == 3


@pytest.mark.parametrize("first,second", [
    (done(dict(type="delete", entry_id=7), dict(type="delete", entry_id=4)), delete(7)),
    (delete(7), delete(4)),
    (delete(7), done(dict(type="add", item="auto", amount=50)))])
def test_different_targets_after_a_second_look_must_become_a_question(first, second):
    sarvam, result = twins(first, second, ask(WHICH))
    assert (result.question, result.actions) == (WHICH, [])
    assert len(sarvam.asked) == 3


def test_no_question_after_that_means_nothing_is_saved():
    with pytest.raises(NotUnderstood):
        twins(delete(7), delete(4), delete(4))


@pytest.mark.parametrize("text,reply", [
    ("auto 120 alla, 140 aanu", retotal(7, 140)),
    ("90 wali auto hata do", delete(4)),
    ("kal wala auto delete kar do", delete(4)),
    ("आज वाला auto हटा दो", delete(7))])
def test_a_settled_target_needs_one_call(text, reply):
    sarvam, result = twins(reply, text=text)
    assert result.actions and len(sarvam.asked) == 1


def test_a_day_word_for_the_other_entry_does_not_settle_it():
    sarvam, _ = twins(delete(7), delete(7), text="kal wala auto hata do")
    assert len(sarvam.asked) == 2


@pytest.mark.parametrize("change", [
    dict(type="change", entry_id=7, date="2026-12-24"),
    dict(type="change", entry_id=7, category="fuel", user_named_category=True)])
def test_change_without_an_amount_is_not_doubted_as_a_new_expense(change):
    sarvam = FakeSarvam(replies=[done(change)])
    assert run(sarvam, text="woh auto theek karo").actions[0].type == "change"
    assert len(sarvam.asked) == 1


def test_change_turned_into_an_add_asks_instead_of_saving():
    add = done(dict(type="add", item="auto", amount=150))
    sarvam = FakeSarvam(replies=[retotal(7, 150), add, ask("Naya ya purana?")])
    result = run(sarvam, text="auto 150")
    assert (result.question, result.actions) == ("Naya ya purana?", [])
    assert '"ask"' in sarvam.asked[1][-1]["content"]


@pytest.mark.parametrize("question", [WHICH, "120 wala ya 90 wala?", "आज वाला या कल वाला?"])
def test_an_answer_to_which_one_is_not_asked_again(question):
    talk = [{"role": "user", "content": "auto hata do"}, {"role": "assistant", "content": question}]
    sarvam, result = twins(delete(4), text="doosra wala", talk=talk)
    assert result.actions[0].entry_id == 4 and len(sarvam.asked) == 1


def test_same_names_are_still_checked_after_another_question():
    talk = [{"role": "user", "content": "auto galat hai"}, {"role": "assistant", "content": "Kitna tha?"}]
    sarvam, result = twins(retotal(7, 150), ask(WHICH), text="150", talk=talk)
    assert result.question == WHICH


def test_numbers_from_earlier_turns_settle_the_target():
    talk = [{"role": "user", "content": "90 wali auto galat hai"}, {"role": "assistant", "content": "Kitna tha?"}]
    sarvam, _ = twins(retotal(4, 100), text="100", talk=talk)
    assert len(sarvam.asked) == 1


def adds(*pairs):
    return done(*[dict(type="add", item=item, amount=amount) for item, amount in pairs])


THREE = "chai 40, samosa 35, auto 120"
ALL_THREE = adds(("chai", 40), ("samosa", 35), ("auto", 120))


@pytest.mark.parametrize("text,wrong", [
    (THREE, adds(("chai", 195))),
    ("samosa 30 ka, auto bhi liya", adds(("samosa", 30), ("auto", 120))),
    ("sabzi 130", adds(("sabzi", 1300)))])
def test_a_contradicted_amount_is_never_saved(text, wrong):
    with pytest.raises(NotUnderstood):
        run(FakeSarvam(replies=[wrong, wrong, wrong]), text=text)
    assert run(FakeSarvam(replies=[wrong, wrong, ask("Kitna?")]), text=text).question == "Kitna?"


@pytest.mark.parametrize("text,wrong,right", [
    (THREE, adds(("chai", 195)), ALL_THREE),
    ("chai 40 aur auto 70", adds(("chai", 40)), adds(("chai", 40), ("auto", 70)))])
def test_merged_or_dropped_amounts_are_looked_at_again(text, wrong, right):
    sarvam = FakeSarvam(replies=[wrong, right])
    assert len(run(sarvam, text=text).actions) == len(json.loads(right)["actions"])
    assert "40" in sarvam.asked[1][-1]["content"]


@pytest.mark.parametrize("text,amount", [
    ("2 kilo pyaz dedh sau ka", 150), ("12 anda 84 ka", 84), ("sau rupaye ka doodh", 100),
    ("2 lakh fees", 200000), ("10 hazaar kiraya", 10000), ("2 hazaar 500 ka saman", 2500),
    ("ek kilo cheeni pachaas", 50)])
def test_number_words_and_quantities_still_work(text, amount):
    reply = adds(("saman", amount))
    sarvam = FakeSarvam(replies=[reply, reply])
    assert run(sarvam, text=text).actions[0].amount_paise == amount * 100
    assert len(sarvam.asked) <= 2


def test_amount_copied_without_any_digits_is_looked_at_again():
    sarvam = FakeSarvam(replies=[adds(("sabzi", 120)), ask("Kitne ki?")])
    assert run(sarvam, text="sabzi li").question == "Kitne ki?"


@pytest.mark.parametrize("text,talk", [
    ("sabzi 120", []), ("सब्ज़ी १२०", []), ("haan", [{"role": "user", "content": "sabzi 120"}])])
def test_amount_said_in_digits_needs_no_second_look(text, talk):
    sarvam = FakeSarvam(replies=[adds(("sabzi", 120))])
    run(sarvam, text=text, talk=talk)
    assert len(sarvam.asked) == 1


def test_digits_in_our_own_question_do_not_count():
    sarvam = FakeSarvam(replies=[adds(("sabzi", 120))] * 2)
    run(sarvam, text="haan", talk=[{"role": "assistant", "content": "120 wala?"}])
    assert len(sarvam.asked) == 2


def test_lookup_needs_only_its_dates():
    assert SCHEMA["properties"]["lookup"]["anyOf"][0]["required"] == ["start", "end"]


def renamed(learned, category, old_by_user=False):
    old = Entry(7, 1, "auto", 12000, "local_travel", TODAY, old_by_user, 1)
    reply = done(dict(type="change", entry_id=7, item="petrol", category=category))
    sarvam = FakeSarvam(replies=[reply])
    return interpret(sarvam, "woh petrol tha", "hi-IN", [old], ["Goa trip"], learned, [], TODAY).actions[0]


@pytest.mark.parametrize("learned,category,expected", [
    ({"petrol": "Goa trip"}, "fuel", "Goa trip"), ({}, "fuel", "fuel"),
    ({}, "other", None), ({}, None, None), ({"petrol": "Goa trip"}, None, "Goa trip")])
def test_rename_uses_the_remembered_category(learned, category, expected):
    action = renamed(learned, category, old_by_user=True)
    assert (action.category, action.by_user) == (expected, False)


def test_flagged_other_counts_only_when_it_is_the_whole_change():
    other = dict(type="change", entry_id=7, category="other", user_named_category=True)
    assert changed(other, "isko other mein daalo").category == "other"
    action = changed({**other, "amount": 150})
    assert (action.category, action.by_user) == (None, False)


def test_flagged_other_does_not_beat_a_remembered_category():
    add = dict(type="add", item="auto", amount=90, category="other", user_named_category=True)
    action = run(FakeSarvam(replies=[done(add)]), text="auto 90").actions[0]
    assert (action.category, action.by_user) == ("Goa trip", False)


def test_model_is_given_exact_date_ranges():
    sarvam = FakeSarvam(replies=[done(CHAI)])
    run(sarvam)
    system = sarvam.asked[0][0]["content"]
    for part in ("yesterday: 2026-12-24 to 2026-12-24", "this week: 2026-12-21 to 2026-12-25",
                 "last week: 2026-12-14 to 2026-12-20", "this month: 2026-12-01 to 2026-12-25",
                 "last month: 2026-11-01 to 2026-11-30"):
        assert part in system, part


@pytest.mark.parametrize("question", ["2026-12-24 wala?", "२०२६-१२-२४ वाला?"])
def test_question_with_an_iso_date_is_bad(question):
    sarvam = FakeSarvam(replies=[ask(question), ask("Kal wala?")])
    assert run(sarvam).question == "Kal wala?"


def test_all_calls_share_one_deadline(monkeypatch):
    clock = iter([100.0, 101.0, 112.0, 121.0])
    monkeypatch.setattr("app.interpret.time.monotonic", lambda: next(clock))
    sarvam = FakeSarvam(replies=["{oops", delete(99), done(CHAI)])
    with pytest.raises(NotUnderstood):
        run(sarvam)
    assert sarvam.timeouts == [19.0, 8.0]


def test_expired_deadline_is_unavailable(monkeypatch):
    clock = iter([100.0, 101.0, 120.5])
    monkeypatch.setattr("app.interpret.time.monotonic", lambda: next(clock))
    sarvam = FakeSarvam(replies=["{oops", done(CHAI)])
    with pytest.raises(SarvamUnavailable):
        run(sarvam)
    assert len(sarvam.asked) == 1


def test_correction_in_number_words_costs_at_most_one_extra_look():
    sarvam = FakeSarvam(replies=[retotal(7, 150)] * 2)
    assert run(sarvam, text="auto ek sau bees nahi, dedh sau").actions[0].amount_paise == 15000
    check = sarvam.asked[1][-1]["content"]
    assert len(sarvam.asked) == 2 and "repeat your reply unchanged" in check


def test_invented_amount_without_any_digits_is_looked_at_again():
    sarvam = FakeSarvam(replies=[adds(("sabzi", 75)), ask("Kitne ki?")])
    assert run(sarvam, text="sabzi li").question == "Kitne ki?"


@pytest.mark.parametrize("amount,strict", [(120, True), (75, False)])
def test_an_amount_matching_an_old_entry_gets_the_stricter_check(amount, strict):
    sarvam = FakeSarvam(replies=[adds(("sabzi", amount))] * 2)
    run(sarvam, text="sabzi li")
    check = sarvam.asked[1][-1]["content"]
    assert ("Did the person say" in check) is strict
    assert ("repeat your reply unchanged" in check) is not strict


COFFEE = Entry(1, 1, "chai", 4000, "chai_snacks", TODAY, False, 1)


def recost(text, *replies, talk=()):
    sarvam = FakeSarvam(replies=list(replies))
    return sarvam, interpret(sarvam, text, "hi-IN", [COFFEE], [], {}, list(talk), TODAY)


@pytest.mark.parametrize("text", [
    "coffee 40, nahi nahi 50 ki thi", "चाय 40 nahi 50", "nahi 50 ki thi, 40 nahi",
    "coffee chalis nahi pachaas", "chai chalis nahi pachaas"])
def test_change_is_checked_unless_old_amount_and_name_were_both_said(text):
    change = retotal(1, 50)
    sarvam, result = recost(text, change, ask("Kaunsa?"))
    check = sarvam.asked[1][-1]["content"]
    assert result.question == "Kaunsa?" and '"item": "chai"' in check and "unchanged" in check


def test_old_amount_and_name_together_need_one_call():
    sarvam, result = recost("Chai 40 nahi, 50 thi", retotal(1, 50))
    assert result.actions[0].amount_paise == 5000 and len(sarvam.asked) == 1


@pytest.mark.parametrize("text,amount", [
    ("saadhe 3 hazaar", 3500), ("sava 2 lakh", 225000), ("paune 3 hazaar", 2750),
    ("2 hazaar paanch sau", 2500), ("saadhe 4 sau", 450), ("సాడే 3 వేలు", 3500),
    ("saadhe 3 ஆயிரத்து", 3500), ("সাড়ে 3 শো", 350)])
def test_fractions_before_a_unit_are_kept(text, amount):
    reply = adds(("kiraya", amount))
    sarvam = FakeSarvam(replies=[reply, reply])
    assert run(sarvam, text=text).actions[0].amount_paise == amount * 100


def test_unit_numbers_are_not_quoted_back():
    reply = adds(("kiraya", 9000))
    sarvam = FakeSarvam(replies=[reply, ask("Kitna?")])
    run(sarvam, text="saadhe 3 hazaar kiraya, 70 auto")
    check = sarvam.asked[1][-1]["content"]
    assert "70" in check and "3000" not in check


@pytest.mark.parametrize("text,wrong", [
    ("toffee 8", adds(("toffee", 80))), ("toffee 5 aur pen 7", adds(("saman", 12))),
    ("toffee 5, auto bhi liya", adds(("toffee", 5), ("auto", 120)))])
def test_wrong_small_prices_are_never_saved(text, wrong):
    with pytest.raises(NotUnderstood):
        run(FakeSarvam(replies=[wrong] * 3), text=text)


@pytest.mark.parametrize("text,reply,calls", [
    ("toffee 5, pen 7", adds(("toffee", 5), ("pen", 7)), 1),
    ("2 samosa 8 wale", adds(("samosa", 16)), 2),
    ("2 samosa 8 wale", adds(("samosa", 8)), 2),
    ("2 kilo pyaz dedh sau ka", adds(("pyaz", 150)), 2)])
def test_small_numbers_still_work(text, reply, calls):
    sarvam = FakeSarvam(replies=[reply, reply])
    assert run(sarvam, text=text).actions
    assert len(sarvam.asked) == calls


@pytest.mark.parametrize("text,entry_id", [
    ("aajker auto hata do", 7), ("আজকের auto", 7), ("kalker auto", 4), ("গতকালের auto", 4),
    ("कालचा auto", 4), ("आजची auto", 7), ("நேற்றைய auto", 4), ("నిన్నటి auto", 4),
    ("ಇವತ್ತಿನ auto", 7), ("ഇന്നലത്തെ auto", 4), ("ગઈકાલનો auto", 4), ("ଆଜିର auto", 7)])
def test_of_today_and_of_yesterday_name_a_day(text, entry_id):
    sarvam, _ = twins(delete(entry_id), text=text)
    assert len(sarvam.asked) == 1


@pytest.mark.parametrize("replies", [["{oops", "{oops"], [delete(7), delete(4), "{private words"]])
def test_not_understood_holds_no_model_text(replies):
    with pytest.raises(NotUnderstood) as caught:
        twins(*replies)
    assert caught.value.__context__ is None and caught.value.__cause__ is None


BUSY = SarvamUnavailable("ask: busy", retryable=True)


def ticking(monkeypatch, *times):
    clock, slept = iter(times), []
    monkeypatch.setattr("app.interpret.time.monotonic", lambda: next(clock))
    monkeypatch.setattr("app.interpret.time.sleep", slept.append)
    return slept


def test_a_busy_chat_call_is_retried_once(monkeypatch):
    slept = ticking(monkeypatch, 0, 1, 2, 3)
    sarvam = FakeSarvam(replies=[BUSY, done(CHAI)])
    assert run(sarvam).actions and slept == [1]
    assert sarvam.timeouts == [19, 17]


def test_a_second_busy_reply_is_final(monkeypatch):
    ticking(monkeypatch, 0, 1, 2, 3)
    sarvam = FakeSarvam(replies=[BUSY, BUSY])
    with pytest.raises(SarvamUnavailable):
        run(sarvam)
    assert len(sarvam.asked) == 2


@pytest.mark.parametrize("error,now", [(BUSY, 15.5), (SarvamUnavailable("down"), 2)])
def test_no_retry_when_late_or_not_busy(monkeypatch, error, now):
    ticking(monkeypatch, 0, 1, now)
    sarvam = FakeSarvam(replies=[error])
    with pytest.raises(SarvamUnavailable):
        run(sarvam)
    assert len(sarvam.asked) == 1


def looked(text, *replies):
    sarvam = FakeSarvam(replies=list(replies))
    return sarvam, interpret(sarvam, text, "hi-IN", [COFFEE], [], {}, [], TODAY)


def test_unfiltered_lookup_naming_an_item_is_looked_at_again():
    plain, filtered = done(lookup=WEEK), done(lookup={**WEEK, "item": "chai"})
    sarvam, result = looked("chai pe kitna gaya", plain, filtered)
    assert result.lookup.item == "chai" and '"chai"' in sarvam.asked[1][-1]["content"]


@pytest.mark.parametrize("text,reply", [
    ("kitna gaya", done(lookup=WEEK)), ("chai pe kitna", done(lookup={**WEEK, "item": "chai"}))])
def test_other_lookups_need_one_call(text, reply):
    sarvam, _ = looked(text, reply)
    assert len(sarvam.asked) == 1


def test_second_look_at_a_lookup_cannot_start_saving():
    sarvam, result = looked("chai pe kitna gaya", done(lookup=WEEK), done(CHAI), ask("Kya?"))
    assert (result.question, result.actions) == ("Kya?", [])


def test_which_one_is_not_contradicted_by_the_retotal_check():
    sarvam, _ = twins(retotal(7, 100), ask(WHICH), text="the auto was 100")
    check = sarvam.asked[1][-1]["content"]
    assert "share a name" in check and "unchanged" not in check


def test_shared_name_that_was_not_said_gets_both_checks():
    sarvam, _ = twins(retotal(7, 100), ask(WHICH), text="rickshaw 100")
    check = sarvam.asked[1][-1]["content"]
    assert "share a name" in check and "unchanged" in check


def test_wordless_change_gets_one_instruction_that_also_covers_the_amount():
    sarvam, _ = recost("coffee chalis nahi pachaas", retotal(1, 50), ask("Kaunsa?"))
    check = sarvam.asked[1][-1]["content"]
    assert "no new amount" in check and "Amounts said in words are correct" not in check
