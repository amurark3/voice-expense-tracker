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


def changed(change):
    """A change is looked at twice, so the model is heard twice."""
    return run(FakeSarvam(replies=[done(change)] * 2)).actions[0]


def test_field_name_as_item_is_dropped():
    assert changed(dict(type="change", entry_id=7, item="amount", amount=150)).item is None


def test_user_correction_beats_the_model():
    add = dict(type="add", item="Auto", amount=90, category="local_travel")
    assert run(FakeSarvam(replies=[done(add)])).actions[0].category == "Goa trip"
    named = {**add, "category": "fuel", "user_named_category": True}
    assert run(FakeSarvam(replies=[done(named)])).actions[0].category == "fuel"


def test_talk_comes_before_the_new_sentence():
    sarvam = FakeSarvam(replies=[done(CHAI)])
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
    action = changed(named)
    assert (action.category, action.by_user) == ("Shaadi", True)
    renamed = dict(type="change", entry_id=7, item="petrol", category="fuel")
    assert changed(renamed).category == "fuel"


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
    assert run(FakeSarvam(replies=[json.dumps(reply)])).actions[0].type == "delete"


OLD_AUTO = Entry(4, 1, "Auto", 9000, "local_travel", date(2026, 12, 24), False, 1)


def twins(*replies):
    sarvam = FakeSarvam(replies=list(replies))
    return sarvam, interpret(sarvam, "auto hata do", "hi-IN", [AUTO, OLD_AUTO], [], {}, [], TODAY)


def test_change_among_same_named_entries_is_looked_at_again():
    sarvam, result = twins(done(dict(type="delete", entry_id=7)), ask("Aaj wala ya kal wala?"))
    assert (result.question, result.actions) == ("Aaj wala ya kal wala?", [])
    assert "4" in sarvam.asked[1][-1]["content"]


def test_second_look_is_final():
    delete = done(dict(type="delete", entry_id=4))
    sarvam, result = twins(delete, delete)
    assert result.actions[0].entry_id == 4 and len(sarvam.asked) == 2


def test_second_look_does_not_use_up_the_retry():
    delete = done(dict(type="delete", entry_id=7))
    sarvam, result = twins(delete, "{oops", delete)
    assert result.actions[0].entry_id == 7 and len(sarvam.asked) == 3


def test_adds_need_no_second_look():
    sarvam, _ = twins(done(CHAI))
    assert len(sarvam.asked) == 1


def test_lookup_needs_only_its_dates():
    assert SCHEMA["properties"]["lookup"]["anyOf"][0]["required"] == ["start", "end"]


COPIED = done(dict(type="add", item="sabzi", amount=120, category="vegetables_fruit"))


def test_amount_copied_from_an_entry_is_looked_at_again():
    sarvam = FakeSarvam(replies=[COPIED, ask("Kitne ki?")])
    assert run(sarvam, text="sabzi li").question == "Kitne ki?"
    assert "amount" in sarvam.asked[1][-1]["content"]


@pytest.mark.parametrize("text,talk", [
    ("sabzi 120", []), ("सब्ज़ी १२०", []), ("haan", [{"role": "user", "content": "sabzi 120"}])])
def test_amount_said_in_digits_needs_no_second_look(text, talk):
    sarvam = FakeSarvam(replies=[COPIED])
    run(sarvam, text=text, talk=talk)
    assert len(sarvam.asked) == 1


def test_digits_in_our_own_question_do_not_count():
    sarvam = FakeSarvam(replies=[COPIED, COPIED])
    run(sarvam, text="haan", talk=[{"role": "assistant", "content": "120 wala?"}])
    assert len(sarvam.asked) == 2


def test_second_look_gives_the_days():
    sarvam, _ = twins(done(dict(type="delete", entry_id=4)), done(dict(type="delete", entry_id=4)))
    check = sarvam.asked[1][-1]["content"]
    assert "2026-12-25" in check and "2026-12-24" in check and "kal" in check


def test_a_change_is_checked_against_being_a_new_expense():
    change = done(dict(type="change", entry_id=7, amount=150))
    sarvam = FakeSarvam(replies=[change, done(dict(type="add", item="auto", amount=150))])
    assert run(sarvam, text="auto 150").actions[0].type == "add"
    assert '"add"' in sarvam.asked[1][-1]["content"]


@pytest.mark.parametrize("reply", [
    dict(type="change", entry_id=7, amount=150), dict(type="delete", entry_id=4)])
def test_an_answer_to_our_question_is_not_checked_again(reply):
    sarvam = FakeSarvam(replies=[done(reply)])
    talk = [{"role": "user", "content": "auto hata do"}, {"role": "assistant", "content": "Kaunsa?"}]
    interpret(sarvam, "kal wala, 150", "hi-IN", [AUTO, OLD_AUTO], [], {}, talk, TODAY)
    assert len(sarvam.asked) == 1
