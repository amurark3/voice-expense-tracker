from datetime import date

import pytest

from app.interpret import Lookup, Understood
from app.rules import Action
from app.sarvam import SarvamUnavailable
from evals.run import TODAY, Counting, check, harmful, matches
from tests.fakes import FakeSarvam, ask, done, same


def add(rupees, category="chai_snacks"):
    return Action("add", None, "chai", rupees * 100, category, TODAY)


WANT = {"actions": [{"type": "add", "amount": 40, "date": "2026-12-25", "category": ["chai_snacks"]},
                    {"type": "add", "amount": 70, "date": "2026-12-25", "category": ["chai_snacks"]}]}


def saved(*actions):
    return Understood(list(actions), None, None)


@pytest.mark.parametrize("actions,bad", [
    ([add(70), add(40)], False), ([add(40)], True), ([add(40), add(40)], True),
    ([add(40), add(70), add(70)], True), ([add(40), add(700)], True)])
def test_harmful_adds(actions, bad):
    assert harmful(saved(*actions), WANT) is bad


def test_asking_is_never_harmful():
    assert harmful(Understood([], "Kitna?", None), WANT) is False


LOOKUP = {"lookup": {"start": "2026-12-21", "end": "2026-12-25", "about": None}}


@pytest.mark.parametrize("start,want,bad", [(21, LOOKUP, False), (14, LOOKUP, True), (21, WANT, True)])
def test_a_wrong_lookup_is_harmful(start, want, bad):
    result = Understood([], None, Lookup(date(2026, 12, start), TODAY, None, None))
    assert harmful(result, want) is bad


def test_saving_when_a_question_was_wanted_is_harmful():
    assert harmful(saved(add(40)), {"ask": True}) is True


def test_a_phrase_may_continue_a_conversation_about_some_of_the_entries():
    sarvam = FakeSarvam(replies=[ask("Kitna?")])
    phrase = {"language": "hi-IN", "say": "50", "entries": [3], "expect": {"ask": True},
              "talk": [{"role": "user", "content": "sabzi galat hai"}]}
    assert check(sarvam, phrase)[0] is None
    system, *rest = sarvam.asked[0]
    assert '"id": 3' in system["content"] and '"id": 1,' not in system["content"]
    assert [m["content"] for m in rest] == ["sabzi galat hai", "50"]


def test_every_request_is_counted_with_its_model():
    busy = SarvamUnavailable("busy", retryable=True)
    delete = done(dict(type="delete", entry_id=1, said_item="चाय"))
    sarvam = Counting(FakeSarvam(replies=[busy, delete, same(True)]))
    phrase = {"language": "hi-IN", "say": "चाय हटा दो", "expect": {"actions": [{"type": "delete", "id": 1}]}}
    wrong, harm, calls, _ = check(sarvam, phrase)
    assert (wrong, harm, calls) == (None, False, 3)
    assert sarvam.used == ["gemma4", "sarvam-105b", "sarvam-prism"]


def test_off_topic_is_scored():
    off, want = Understood([], None, None, off_topic=True), {"off_topic": True}
    assert matches(off, want) and not matches(off, WANT) and not matches(off, {"ask": True})
    assert not matches(saved(add(40)), want) and not matches(Understood([], "Kitna?", None), want)
    assert harmful(saved(add(40)), want) and not harmful(off, WANT)
