import json
from datetime import date

import pytest

from app.instructions import SCHEMA
from app.interpret import Lookup, NotUnderstood, interpret
from app.sarvam import SarvamUnavailable
from app.store import Entry
from tests.fakes import CHAI, FakeSarvam, ask, done, looking, not_found, same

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


def changed(change, text="auto 120 nahi 150 tha"):
    return run(FakeSarvam(replies=[done({**change, "said_item": "auto"}), same(True)]), text=text).actions[0]


def test_field_name_as_item_is_dropped():
    assert changed(dict(type="change", entry_id=7, item="amount", amount=150)).item is None


def test_user_correction_beats_the_model():
    add = dict(type="add", item="Auto", amount=90, category="local_travel")
    assert run(FakeSarvam(replies=[done(add)]), text="auto 90").actions[0].category == "Goa trip"
    named = {**add, "category": "fuel", "user_named_category": True}
    assert run(FakeSarvam(replies=[done(named)]), text="auto 90").actions[0].category == "fuel"


def test_talk_comes_before_the_new_sentence():
    sarvam = FakeSarvam(replies=[done(CHAI), {"correction": 0}, done(CHAI)])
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
    sarvam = FakeSarvam(replies=["{oops", done(CHAI), {"correction": 0}])
    run(sarvam)
    first, second = sarvam.asked
    assert second[:len(first)] == first and len(second) == len(first) + 2
    assert second[len(first)] == {"role": "assistant", "content": "{oops"}


@pytest.mark.parametrize("empty", [done(), done(dict(type="delete", entry_id=99))])
def test_a_request_about_something_not_listed_is_not_found(empty):
    sarvam = FakeSarvam(replies=[empty, not_found(), same()])
    assert run(sarvam, text="lassi wali entry hata do").not_found
    assert '"not_found"' in sarvam.asked[1][-1]["content"]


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
    assert changed(renamed, "auto nahi petrol tha").category == "fuel"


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
    assert SCHEMA["properties"]["actions"]["items"]["required"] == ["type", "said_item"]


def test_short_actions_are_accepted():
    reply = {"status": "done", "question": None, "lookup": None,
             "actions": [{"type": "delete", "said_item": "auto", "entry_id": 7}]}
    assert run(FakeSarvam(replies=[json.dumps(reply), same(True)]), text="auto hata do").actions[0].type == "delete"


def test_lookup_needs_only_its_dates():
    assert SCHEMA["properties"]["lookup"]["anyOf"][0]["required"] == ["start", "end"]


def renamed(learned, category, old_by_user=False):
    old = Entry(7, 1, "auto", 12000, "local_travel", TODAY, old_by_user, 1)
    reply = done(dict(type="change", entry_id=7, item="petrol", category=category, said_item="auto"))
    sarvam = FakeSarvam(replies=[reply, same(True)])
    return interpret(sarvam, "auto nahi petrol tha", "hi-IN", [old], ["Goa trip"], learned, [], TODAY).actions[0]


@pytest.mark.parametrize("learned,category,expected", [
    ({"petrol": "Goa trip"}, "fuel", "Goa trip"), ({}, "fuel", "fuel"),
    ({}, "other", None), ({}, None, None), ({"petrol": "Goa trip"}, None, "Goa trip")])
def test_rename_uses_the_remembered_category(learned, category, expected):
    action = renamed(learned, category, old_by_user=True)
    assert (action.category, action.by_user) == (expected, False)


def test_flagged_other_counts_only_when_it_is_the_whole_change():
    other = dict(type="change", entry_id=7, category="other", user_named_category=True)
    assert changed(other, "auto other mein daalo").category == "other"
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


DELETE = done(dict(type="delete", entry_id=7, said_item="juice"))


@pytest.mark.parametrize("replies", [["{oops"] * 2, [DELETE, same(0.5), "{private words", "{private words"]])
def test_not_understood_holds_no_model_text(replies):
    with pytest.raises(NotUnderstood) as caught:
        run(FakeSarvam(replies=replies), text="juice hata do")
    assert caught.value.__context__ is None and caught.value.__cause__ is None


def looked(text, *replies):
    sarvam = FakeSarvam(replies=list(replies))
    return sarvam, interpret(sarvam, text, "hi-IN", [Entry(1, 1, "chai", 4000, "chai_snacks", TODAY, False, 1)], [], {}, [], TODAY)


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


def test_model_is_told_that_a_price_taken_back_is_not_an_expense():
    sarvam = FakeSarvam(replies=[done(CHAI)])
    run(sarvam)
    assert "took back" in sarvam.asked[0][0]["content"]


def test_a_question_over_200_characters_is_bad():
    sarvam = FakeSarvam(replies=[ask("a" * 201), ask("a" * 200)])
    assert run(sarvam).question == "a" * 200
    assert len(sarvam.asked) == 2


def test_a_long_question_after_a_doubt_is_bad_too():
    with pytest.raises(NotUnderstood):
        run(FakeSarvam(replies=[DELETE, same(0.5), ask("a" * 201), ask("a" * 201)]), text="juice hata do")
