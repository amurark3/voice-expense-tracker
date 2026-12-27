"""A finished lookup can refine a read, never authorize a write or seed an open question."""
import json
from datetime import timedelta

import pytest

from app import recording
from app.goals import GoalChange
from app.goal_request import GoalRequest
from app.interpret import Understood
from app.rules import Action
from app.sarvam import SarvamUnavailable
from tests.fakes import CHAI, FakeSarvam, ask, done, looking, off_topic
from tests.test_recording import DAY, NOW, TODAY, mine, say  # noqa: F401


def test_last_month_and_auto_are_read_only_and_short_lived(say):
    month = looking("2026-11-01", "2026-11-30")
    auto = {**month, "item": "auto"}
    fake = FakeSarvam(replies=[done(lookup=TODAY), off_topic(), done(lookup=month),
                              ask("How much?"), done(lookup=auto), done(CHAI)])
    say(fake, "where did my money go today?", "one")
    assert say(fake, "and last month?", "two").kind == "answered"
    assert "auto" in say(fake, "what about auto?", "three").answer
    assert json.loads(fake.asked[-1][1]["content"]) == [TODAY, month]
    assert "where did my money go" not in str(fake.asked[-1])
    assert fake.asked[-1][-1]["content"] == "what about auto?"
    assert say(fake, "chai 40", "four", NOW + timedelta(minutes=5)).kind == "saved"
    assert len(fake.asked[-1]) == 2


@pytest.mark.parametrize("attack", ["add", "change", "delete", "set", "remove", "question"])
def test_even_a_validated_proposal_from_history_cannot_write_or_ask(say, mine, store, monkeypatch, attack):
    say(FakeSarvam(replies=[done(CHAI)]), "chai 40", "add")
    store.apply(mine, [], "goal", GoalChange(DAY, 100000, 900000))
    before = store.entries(mine, DAY), store.goal(mine), store.edits(mine)
    say(FakeSarvam(replies=[done(lookup=TODAY), done(lookup=TODAY)]), "chai 40, where did it go?", "look")
    calls = []

    def proposed(*args, **kwargs):
        calls.append(args[6])
        if not calls[-1]:
            return Understood([], None, None, off_topic=True)
        if attack in ("remove", "set"):
            return Understood([], None, None, goal=GoalRequest(attack, saving=50000 if attack == "set" else None))
        if attack == "question":
            return Understood([], "Save it?", None)
        return Understood([Action(attack, 1, "chai", 4000, "chai_snacks", DAY)], None, None)

    monkeypatch.setattr(recording, "interpret", proposed)
    result = say(FakeSarvam(), "and last month?", "new")
    assert calls[0] == [] and len(calls[1]) == 2
    assert result.kind == "off_topic" and not result.question
    assert (store.entries(mine, DAY), store.goal(mine), store.edits(mine)) == before
    assert not store.batch(mine, "new") and store.get_talk(mine) is None


def test_open_question_and_plain_purchase_use_only_their_own_evidence(say):
    fake = FakeSarvam(replies=[done(lookup=TODAY), ask("How much?"), off_topic(), done(CHAI)])
    say(fake, "how much did I spend?", "one")
    assert say(fake, "chai", "two").kind == "ask"
    assert say(fake, "40", "three").kind == "saved"
    assert [m["content"] for m in fake.asked[-1][1:]] == ["chai", "How much?", "40"]


def test_context_cannot_replace_a_purchase_and_failure_cannot_lose_an_answer(say):
    fake = FakeSarvam(replies=[done(lookup=TODAY), done(lookup=TODAY),
                              SarvamUnavailable("down"), SarvamUnavailable("down"), done(CHAI)])
    say(fake, "spent today?", "one")
    assert say(fake, "and today?", "two").kind == "answered"
    assert say(fake, "chai 40", "three").kind == "saved"
    assert len(fake.asked[-1]) == 2


@pytest.mark.parametrize("kind,fields", [
    ("create", {"name": "Trip", "target": 10000}),
    ("edit", {"fixed": False}), ("edit", {"target": 40000}),
    ("put", {"amount": 8000}), ("take", {"amount": 2000}),
    ("first", {}), ("remove", {}), ("confirm", {})])
def test_a_previous_lookup_cannot_authorize_any_pot_step(say, mine, store, monkeypatch, kind, fields):
    from app.pot_talk import PotStep
    from app.pots import PotChange

    number = store.apply(mine, [], "start", PotChange(DAY, "create", None,
                         dict(name="Goa", target=20000, saved=2000)))[0]
    before = store.pot_detail(mine, number, DAY), store.edits(mine)
    say(FakeSarvam(replies=[done(lookup=TODAY)]), "what did I spend today?", "read")
    calls = []

    def proposed(*args, **kwargs):
        calls.append(args[6])
        if not calls[-1]:
            return Understood([], None, None, off_topic=True)
        if kind == "confirm":
            step = PotStep(question="Remove Goa?", waiting={"ask": "confirm"})
        else:
            step = PotStep(change=PotChange(DAY, kind, None if kind == "create" else number, fields))
        return Understood([], step.question, None, pot=step)

    monkeypatch.setattr(recording, "interpret", proposed)
    result = say(FakeSarvam(), "and Goa?", "next")
    assert calls[0] == [] and len(calls[1]) == 2
    assert result.kind == "off_topic" and not result.question and not result.batch_id
    assert not store.get_talk(mine) and not store.batch(mine, "next")
    assert (store.pot_detail(mine, number, DAY), store.edits(mine)) == before
    assert store.pots(mine, DAY) == [before[0][0]]
