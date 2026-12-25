"""Hearing the week: munim ji's story first, and the plain summary whenever that does not work."""
import base64
import json
from datetime import timedelta

import pytest

from app import guard
from app.main import create_app
from app.metered import CallsUsedUp
from app.rules import today_india
from app.sarvam import SarvamUnavailable
from tests.calls import code, join, usage
from tests.fakes import FakeSarvam


class FakePerformer:
    def __init__(self, error=None, ready=True):
        self.error, self.ready, self.told = error, ready, []

    def perform(self, text, language):
        self.told.append((text, language))
        if self.error:
            raise self.error
        return b"story"


def spend(client, amount, item="chai", request=None, day=None):
    sent = {"item": item, "amount": amount, "category": "chai_snacks", "request_id": request or f"{item}{amount}"}
    response = client.post("/api/entries", json={**sent, **({"date": day.isoformat()} if day else {})})
    assert response.status_code == 200
    return response.json()["data"]["changes"][0]["after"]["id"]


def hear(client):
    return client.post("/api/summary").json()["data"]


@pytest.fixture
def visit(make):
    def build(performer=None, sarvam=None, **settings):
        client = make(sarvam, **settings)
        client.app.state.performer = performer
        join(client)
        return client
    return build


def sound(data):
    return base64.b64decode(data["audio"])


def test_the_story_is_told_and_shown_without_its_tags(visit):
    performer, sarvam = FakePerformer(), FakeSarvam()
    client = visit(performer, sarvam)
    spend(client, 340)
    data = hear(client)
    assert data.keys() == {"text", "audio", "story"}
    assert (data["story"], sound(data), sarvam.spoken) == (True, b"story", [])
    (told, language), = performer.told
    assert language == "hi-IN" and "<" in told and "340" in data["text"]
    assert not set("<>[]") & set(data["text"])


def test_hearing_it_again_is_free_and_the_same(visit):
    performer = FakePerformer()
    client = visit(performer)
    spend(client, 340)
    assert hear(client) == hear(client) == hear(client)
    assert len(performer.told) == 1 == usage(client, "story") == usage(client, "summary")
    # Still there when the story voice is gone.
    client.app.state.performer = None
    assert hear(client)["story"] is True


def test_without_the_story_voice_the_plain_summary_is_spoken(visit):
    sarvam = FakeSarvam()
    client = visit(None, sarvam)
    spend(client, 340)
    data = hear(client)
    assert (data["story"], sound(data), data["text"]) == (False, b"mp3", sarvam.spoken[0][0])
    assert usage(client, "story") == 0


@pytest.mark.parametrize("error", [SarvamUnavailable("slow"), CallsUsedUp("calls")])
def test_any_failure_gives_the_plain_summary(visit, error):
    performer, sarvam = FakePerformer(error), FakeSarvam()
    client = visit(performer, sarvam)
    spend(client, 340)
    data = hear(client)
    assert (data["story"], sound(data), len(sarvam.spoken)) == (False, b"mp3", 1)
    # Heard again at once, without a second wait.
    assert hear(client) == data
    assert (len(performer.told), len(sarvam.spoken)) == (1, 1)


def test_the_next_day_the_story_is_tried_again(visit, monkeypatch):
    performer = FakePerformer(SarvamUnavailable("slow"))
    client = visit(performer)
    monday = today_india() - timedelta(today_india().weekday())
    tuesday = guard.arrival().replace(year=monday.year, month=monday.month, day=monday.day) + timedelta(1)
    monkeypatch.setattr(guard, "arrival", lambda: tuesday)
    spend(client, 340, day=monday)
    assert hear(client)["story"] is False
    performer.error = None
    monkeypatch.setattr(guard, "arrival", lambda: tuesday + timedelta(1))
    assert hear(client)["story"] is True


def test_nobody_waits_while_the_story_voice_rests(visit):
    performer = FakePerformer(ready=False)
    client = visit(performer)
    spend(client, 340)
    assert hear(client)["story"] is False
    assert performer.told == [] and usage(client, "story") == 0


def test_a_silent_plain_summary_still_shows_and_is_not_kept(visit):
    sarvam = FakeSarvam(fail=True)
    performer = FakePerformer(SarvamUnavailable("down"))
    client = visit(performer, sarvam)
    spend(client, 340)
    data = hear(client)
    assert (data["story"], data["audio"]) == (False, None) and "340" in data["text"]
    performer.error = None
    assert hear(client)["story"] is True


def test_stories_have_their_own_limit_a_day(visit):
    performer = FakePerformer()
    client = visit(performer)
    told = []
    for amount in (300, 400, 500, 600):
        spend(client, amount)
        told.append(hear(client)["story"])
    assert told == [True, True, True, False] and len(performer.told) == 3


def test_the_limit_on_summaries_holds_for_stories_too(visit):
    client = visit(FakePerformer(), summaries_per_day=1)
    spend(client, 300)
    hear(client)
    spend(client, 400)
    assert code(client.post("/api/summary"), 429) == "limit"


def test_an_empty_week_has_no_story(visit):
    performer = FakePerformer()
    client = visit(performer)
    assert hear(client) is None and performer.told == []


def test_names_cannot_add_tags(visit):
    performer = FakePerformer()
    client = visit(performer)
    for number in range(3):
        spend(client, 100, item="[CRY]<shout>chai", request=f"r{number}")
    data = hear(client)
    told = performer.told[0][0]
    assert "[CRY]" not in told and "<shout>" not in told and "CRY shout chai" in data["text"]


def test_the_app_starts_with_and_without_a_story_voice(store):
    from app.config import Settings
    performer = FakePerformer()
    assert create_app(Settings(), store, FakeSarvam(), performer).state.performer is performer
    assert create_app(Settings(), store, FakeSarvam()).state.performer is None


def test_stories_are_private(visit):
    mine = visit(FakePerformer())
    spend(mine, 340)
    hear(mine)
    theirs = visit(FakePerformer())
    assert hear(theirs) is None
    assert "340" not in json.dumps(theirs.get("/api/week").json())
