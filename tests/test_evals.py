import pytest

from app.interpret import Understood
from app.rules import Action
from evals.run import TODAY, harmful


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


def test_asking_or_looking_up_is_never_harmful():
    assert harmful(Understood([], "Kitna?", None), WANT) is False


def test_saving_when_a_question_was_wanted_is_harmful():
    assert harmful(saved(add(40)), {"ask": True}) is True
