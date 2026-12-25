"""The story voice, without the network. The model's ID here is invented."""
import base64
import json
import logging
import re
from dataclasses import replace
from types import SimpleNamespace as NS

import httpx
import pytest
from sarvamai import SarvamAI

from app.config import Settings, load_settings
from app.i18n import LANGUAGES
from app.metered import CallsUsedUp
from app.performer import REST_SECONDS, SECONDS, SLOW_REST_SECONDS, VOICES, Performer, connect
from app.sarvam import SPEAK_SECONDS, SarvamUnavailable
from app.store import Store

MODEL = "story-voice-test"
PAGE_WAITS = 60  # seconds, set in app/static/api.js


class Client:
    def __init__(self, error=None, **reply):
        self.calls, self.error = [], error
        self.reply = NS(**{"audios": [base64.b64encode(b"mp3").decode()], **reply})
        self.text_to_speech = NS(convert=self._convert)

    def _convert(self, **sent):
        self.calls.append(sent)
        if self.error:
            raise self.error
        return self.reply


class Refused(Exception):
    def __init__(self, status_code):
        super().__init__("secret detail")
        self.status_code = status_code


class Clock:
    now = 1000.0

    def __call__(self):
        return self.now


@pytest.fixture
def store(tmp_path):
    return Store(str(tmp_path / "t.db"))


def performer(store, client, per_day=10, clock=None):
    return Performer(client, MODEL, store, per_day, clock or Clock())


def test_it_sends_the_text_with_the_voice_of_the_language(store):
    client = Client()
    assert performer(store, client).perform("<happy>வாங்க!</happy>", "ta-IN") == b"mp3"
    assert client.calls == [dict(text="<happy>வாங்க!</happy>", language_code="ta-IN", model=MODEL,
                                 speaker=VOICES["ta-IN"], output_audio_codec="mp3",
                                 request_options={"timeout_in_seconds": SECONDS, "max_retries": 0})]


def test_every_language_has_a_voice():
    assert VOICES.keys() == LANGUAGES.keys()
    assert all(re.fullmatch(r"[a-z]+_[a-z]+_[a-z_]+", voice) for voice in VOICES.values())


def test_the_page_does_not_give_up_before_the_plain_voice_has_had_its_turn():
    assert SECONDS == 20 and SECONDS + SPEAK_SECONDS < PAGE_WAITS


def test_it_counts_against_the_ceiling_of_all_requests(store):
    client = Client()
    voice = performer(store, client, per_day=2)
    voice.perform("a", "hi-IN"), voice.perform("a", "hi-IN")
    with pytest.raises(CallsUsedUp):
        voice.perform("a", "hi-IN")
    assert len(client.calls) == 2


@pytest.mark.parametrize("status", [401, 403, 404])
def test_after_a_refusal_it_rests_for_an_hour(store, status):
    client, clock = Client(error=Refused(status)), Clock()
    voice = performer(store, client, clock=clock)
    with pytest.raises(SarvamUnavailable):
        voice.perform("a", "hi-IN")
    assert not voice.ready
    with pytest.raises(SarvamUnavailable):
        voice.perform("a", "hi-IN")
    assert len(client.calls) == 1
    clock.now += REST_SECONDS
    client.error = None
    assert voice.ready and voice.perform("a", "hi-IN") == b"mp3"


@pytest.mark.parametrize("error", [Refused(400), Refused(422), Refused(429), Refused(503), httpx.ReadTimeout("slow"), KeyError()])
def test_other_failures_do_not_stop_the_next_try(store, error):
    voice = performer(store, Client(error=error))
    with pytest.raises(SarvamUnavailable):
        voice.perform("a", "hi-IN")
    assert voice.ready


SLOW = (httpx.ReadTimeout("slow"), Refused(504))


@pytest.mark.parametrize("errors,ready", [
    (SLOW[:1], True), (SLOW, False), ((SLOW[0], None, SLOW[1]), True), ((SLOW[0], Refused(400), SLOW[1]), True)])
def test_two_timeouts_in_a_row_make_it_rest_for_ten_minutes(store, errors, ready):
    client, clock = Client(), Clock()
    voice = performer(store, client, clock=clock)
    for error in errors:
        client.error = error
        if error is None:
            voice.perform("a", "hi-IN")
            continue
        with pytest.raises(SarvamUnavailable):
            voice.perform("a", "hi-IN")
    assert voice.ready is ready
    clock.now += SLOW_REST_SECONDS
    assert SLOW_REST_SECONDS == 600 and voice.ready


def test_after_a_rest_one_slow_answer_is_only_one_again(store):
    clock = Clock()
    voice = performer(store, Client(error=SLOW[0]), clock=clock)
    for ready in (True, False):
        with pytest.raises(SarvamUnavailable):
            voice.perform("a", "hi-IN")
        assert voice.ready is ready
    clock.now += SLOW_REST_SECONDS
    with pytest.raises(SarvamUnavailable):
        voice.perform("a", "hi-IN")
    assert voice.ready


@pytest.mark.parametrize("audios", [[], [""], None])
def test_a_reply_without_sound_is_a_failure(store, audios):
    with pytest.raises(SarvamUnavailable):
        performer(store, Client(audios=audios)).perform("a", "hi-IN")


def test_nothing_told_or_configured_gets_out(store, caplog):
    caplog.set_level(logging.DEBUG)
    voice = performer(store, Client(error=Refused(403)))
    with pytest.raises(SarvamUnavailable) as caught:
        voice.perform("chai 40", "hi-IN")
    assert caught.value.__context__ is None and caught.value.__cause__ is None
    settings = replace(Settings(), story_voice_model=MODEL)
    for text in (str(caught.value), caplog.text, repr(voice), repr(settings)):
        assert MODEL not in text and "secret detail" not in text and "chai" not in text
    assert "story voice" in caplog.text


def test_warnings_are_counted_in_the_log_without_their_text(store, caplog):
    client = Client(warnings=["chai was odd", "so was tea"], request_id="abc-1")
    performer(store, client).perform("a", "hi-IN")
    assert "warnings (2)" in caplog.text and "abc-1" in caplog.text and "chai" not in caplog.text


def test_it_exists_only_when_a_model_is_set(store, monkeypatch):
    monkeypatch.delenv("STORY_VOICE_MODEL", raising=False)
    assert load_settings().story_voice_model is None
    assert connect(load_settings(), store, Client()) is None
    monkeypatch.setenv("STORY_VOICE_MODEL", " ")
    assert load_settings().story_voice_model is None
    monkeypatch.setenv("STORY_VOICE_MODEL", MODEL)
    monkeypatch.setenv("STORIES_PER_DAY", "5")
    settings = load_settings()
    assert (settings.story_voice_model, settings.stories_per_day) == (MODEL, 5)
    client = Client()
    connect(settings, store, client).perform("a", "hi-IN")
    assert client.calls[0]["model"] == MODEL


def over_http(handler):
    return SarvamAI(api_subscription_key="not-a-real-key", timeout=20,
                    httpx_client=httpx.Client(transport=httpx.MockTransport(handler)))


def test_the_installed_sdk_passes_on_a_model_it_does_not_know(store):
    sent = []

    def reply(request):
        sent.append((request.url.path, json.loads(request.content), request.extensions["timeout"]["read"]))
        return httpx.Response(200, json={"request_id": "r", "audios": [base64.b64encode(b"mp3").decode()],
                                         "warnings": ["w"]})

    assert performer(store, over_http(reply)).perform("[SIGH] चाय।", "hi-IN") == b"mp3"
    assert sent == [("/text-to-speech", {"text": "[SIGH] चाय।", "language_code": "hi-IN", "model": MODEL,
                                         "speaker": VOICES["hi-IN"], "output_audio_codec": "mp3"}, SECONDS)]


@pytest.mark.parametrize("status,ready", [(401, False), (403, False), (404, False), (422, True), (400, True), (503, True), (429, True)])
def test_the_installed_sdk_reports_refusals_once_and_does_not_retry(store, status, ready):
    sent = []

    def reply(request):
        sent.append(request)
        return httpx.Response(status, json={"error": {"message": "no", "code": "x"}})

    voice = performer(store, over_http(reply))
    with pytest.raises(SarvamUnavailable):
        voice.perform("a", "hi-IN")
    assert (len(sent), voice.ready) == (1, ready)
