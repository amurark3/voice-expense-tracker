"""Hearing the week: the text at once, and its sound in a second request."""
import json
import threading
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta

import pytest

from app.config import Settings
from app.main import create_app
from app.metered import CallsUsedUp
from app.rules import today_india
from app.sarvam import SarvamUnavailable
from app.story import shown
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


class SlowPerformer(FakePerformer):
    """Holds every story until released."""

    def __init__(self):
        super().__init__()
        self.entered, self.gate = threading.Semaphore(0), threading.Event()

    def perform(self, text, language):
        self.entered.release()
        assert self.gate.wait(5), "never released"
        return super().perform(text, language)


def spend(client, amount, item="chai", request=None):
    sent = {"item": item, "amount": amount, "category": "chai_snacks", "request_id": request or f"{item}{amount}"}
    assert client.post("/api/entries", json=sent).status_code == 200


def read(client):
    return client.post("/api/summary").json()["data"]


def listen(client, shown_id=None):
    return client.post("/api/summary/audio", params={"id": shown_id} if shown_id else None)


@pytest.fixture
def visit(make):
    def build(performer=None, sarvam=None, **settings):
        client = make(sarvam, **settings)
        client.app.state.performer = performer
        join(client)
        return client
    return build


def test_the_text_comes_at_once_and_costs_nothing(visit):
    performer, sarvam = FakePerformer(), FakeSarvam()
    client = visit(performer, sarvam, summaries_per_day=0)
    spend(client, 340)
    data = read(client)
    assert data.keys() == {"id", "text", "story"} and data["story"] is True
    assert "340" in data["text"] and not set("<>[]") & set(data["text"])
    assert performer.told == sarvam.spoken == [] and usage(client, "summary") == usage(client, "sarvam") == 0


def test_the_sound_is_the_story_on_the_screen(visit):
    performer, sarvam = FakePerformer(), FakeSarvam()
    client = visit(performer, sarvam)
    spend(client, 340)
    text = read(client)["text"]
    reply = listen(client)
    assert (reply.content, reply.headers["content-type"], sarvam.spoken) == (b"story", "audio/mpeg", [])
    (told, language), = performer.told
    assert language == "hi-IN" and "<" in told
    assert shown(told) == text


def test_hearing_it_again_is_free(visit):
    performer = FakePerformer()
    client = visit(performer)
    spend(client, 340)
    texts = []
    for _ in range(3):
        texts.append(read(client))
        assert listen(client).content == b"story"
    assert texts[0] == texts[1] == texts[2]
    assert len(performer.told) == 1 == usage(client, "story") == usage(client, "summary")


def test_an_expense_added_later_changes_both(visit):
    performer = FakePerformer()
    client = visit(performer)
    spend(client, 340)
    read(client), listen(client)
    spend(client, 500)
    # The sound still belongs to the text that was last shown.
    assert listen(client).content == b"story" and len(performer.told) == 1
    assert "840" in read(client)["text"]
    listen(client)
    assert "840" in performer.told[1][0]


def test_a_text_never_gets_the_sound_of_another(visit):
    """Two tabs: one still shows the old text when the other has already asked for the new one."""
    performer = FakePerformer()
    client = visit(performer)
    spend(client, 340)
    old = read(client)
    assert listen(client, old["id"]).content == b"story"
    spend(client, 500)
    new = read(client)
    assert old["id"] != new["id"] == read(client)["id"]
    assert code(listen(client, old["id"]), 404) == "not_found" and len(performer.told) == 1
    assert listen(client, new["id"]).content == b"story" and "840" in performer.told[1][0]


def test_a_text_replaced_while_waiting_gets_no_sound(visit, monkeypatch):
    performer = FakePerformer()
    client = visit(performer)
    spend(client, 340)
    old = read(client)
    store, looks = client.app.state.store, []
    saved_summary = store.saved_summary

    def replaced_after_the_first_look(*args):
        looks.append(args)
        found = saved_summary(*args)
        return found if len(looks) == 1 else ("another text", b"")

    monkeypatch.setattr(store, "saved_summary", replaced_after_the_first_look)
    assert code(listen(client, old["id"]), 404) == "not_found" and performer.told == []


def test_the_id_must_look_like_one(visit):
    client = visit(FakePerformer())
    assert code(listen(client, "x" * 500), 422) == "invalid"


@pytest.mark.parametrize("performer", [
    FakePerformer(SarvamUnavailable("slow")), FakePerformer(CallsUsedUp("calls")), FakePerformer(ready=False)])
def test_when_the_story_voice_fails_the_usual_voice_reads_the_same_story(visit, performer):
    sarvam = FakeSarvam()
    client = visit(performer, sarvam)
    spend(client, 340)
    data = read(client)
    assert data["story"] is True and listen(client).content == b"mp3"
    assert sarvam.spoken == [(data["text"], "hi-IN")]
    assert listen(client).content == b"mp3" and len(sarvam.spoken) == 1
    assert usage(client, "story") == performer.ready


def test_without_the_setting_the_plain_summary_is_read(visit):
    sarvam = FakeSarvam()
    client = visit(None, sarvam)
    spend(client, 340)
    data = read(client)
    assert data["story"] is False and listen(client).content == b"mp3"
    assert sarvam.spoken == [(data["text"], "hi-IN")]


def test_when_no_voice_works_the_text_stays_and_the_sound_can_be_asked_for_again(visit):
    sarvam = FakeSarvam(fail=True)
    client = visit(FakePerformer(SarvamUnavailable("down")), sarvam)
    spend(client, 340)
    data = read(client)
    assert code(listen(client), 503) == "unavailable" and read(client) == data
    sarvam.fail = False
    assert listen(client).content == b"mp3"


def test_there_is_no_sound_before_a_text_or_for_another_language(visit):
    client = visit(FakePerformer())
    assert code(listen(client), 404) == "not_found"
    assert read(client) is None
    spend(client, 340)
    read(client)
    join(client, "ta-IN")
    assert code(listen(client), 404) == "not_found"
    read(client)
    assert listen(client).status_code == 200


def test_two_taps_do_not_make_two_clips(visit):
    performer = SlowPerformer()
    client = visit(performer)
    spend(client, 340)
    text = read(client)
    with client, ThreadPoolExecutor(1) as pool:
        first = pool.submit(listen, client)
        assert performer.entered.acquire(timeout=5)
        assert code(listen(client), 409) == "busy"
        # The text never waits for the sound.
        assert read(client) == text
        performer.gate.set()
        assert first.result().content == b"story"
    assert listen(client).content == b"story" and len(performer.told) == 1


def test_a_tap_that_just_missed_the_first_clip_gets_it_too(visit, monkeypatch):
    performer = FakePerformer()
    client = visit(performer)
    spend(client, 340)
    read(client)
    store, looks = client.app.state.store, []
    saved_summary = store.saved_summary

    def first_look_is_too_early(*args):
        looks.append(args)
        found = saved_summary(*args)
        return (found[0], b"") if len(looks) == 1 else found

    listen(client)
    monkeypatch.setattr(store, "saved_summary", first_look_is_too_early)
    assert listen(client).content == b"story" and len(performer.told) == 1


def test_a_clip_finished_too_late_does_not_replace_the_new_text(visit):
    performer = SlowPerformer()
    client = visit(performer)
    spend(client, 340)
    read(client)
    with client, ThreadPoolExecutor(1) as pool:
        first = pool.submit(listen, client)
        assert performer.entered.acquire(timeout=5)
        spend(client, 500)
        assert "840" in read(client)["text"]
        performer.gate.set()
        assert first.result().status_code == 200
    listen(client)
    assert "840" in performer.told[-1][0] and len(performer.told) == 2


def test_after_three_stories_in_a_day_the_usual_voice_reads_them(visit):
    performer, sarvam = FakePerformer(), FakeSarvam()
    client = visit(performer, sarvam)
    heard = []
    for amount in (300, 400, 500, 600):
        spend(client, amount)
        assert read(client)["story"] is True
        heard.append(listen(client).content)
    assert heard == [b"story"] * 3 + [b"mp3"] and len(performer.told) == 3


def test_the_limit_on_summaries_is_on_the_sound(visit):
    client = visit(FakePerformer(), summaries_per_day=1)
    spend(client, 300)
    read(client), listen(client)
    spend(client, 400)
    assert "700" in read(client)["text"]
    assert code(listen(client), 429) == "limit"


def test_names_cannot_add_tags(visit):
    performer = FakePerformer()
    client = visit(performer)
    for number in range(3):
        spend(client, 100, item="[CRY]<shout>chai", request=f"r{number}")
    # Only some weeks mention the item, and the amount decides which.
    for number in range(20):
        data = read(client)
        if "CRY shout chai" in data["text"]:
            break
        spend(client, 1, item="[CRY]<shout>chai", request=f"more{number}")
    listen(client)
    told = performer.told[0][0]
    assert "[CRY]" not in told and "<shout>" not in told and "CRY shout chai" in told


def test_someone_back_after_a_gap_is_known(visit):
    client = visit(FakePerformer())
    old = {"item": "x", "amount": 5, "category": "fuel", "date": (today_india() - timedelta(30)).isoformat()}
    assert client.post("/api/entries", json={**old, "request_id": "old"}).status_code == 200
    spend(client, 340)
    assert "कोरा है" in read(client)["text"]


def test_the_app_starts_with_and_without_a_story_voice(store):
    performer = FakePerformer()
    assert create_app(Settings(), store, FakeSarvam(), performer).state.performer is performer
    assert create_app(Settings(), store, FakeSarvam()).state.performer is None


def test_stories_are_private(visit):
    mine = visit(FakePerformer())
    spend(mine, 340)
    read(mine), listen(mine)
    theirs = visit(FakePerformer())
    assert read(theirs) is None and code(listen(theirs), 404) == "not_found"
    assert "340" not in json.dumps(theirs.get("/api/week").json())
