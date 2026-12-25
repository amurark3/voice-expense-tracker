import base64
import json
from types import SimpleNamespace as NS

import httpx
import pytest
from sarvamai import SarvamAI

from app.sarvam import Sarvam, SarvamUnavailable, connect


class Client:
    def __init__(self, error=None):
        self.calls, self.error = [], error
        self.speech_to_text = NS(transcribe=self.record(NS(transcript=" hi ", language_code="hi-IN")))
        self.text_to_speech = NS(convert=self.record(NS(audios=[base64.b64encode(b"mp3").decode()])))
        reply = NS(choices=[NS(message=NS(content="ok"))])
        self.chat = NS(completions_v2=self.record(reply))
        self.decisions = NS(create=self.record(NS(answers={"a": NS(noul=0.9), "b": NS(noul=0.1)})))

    def record(self, result):
        def call(**kwargs):
            if self.error:
                raise self.error
            self.calls.append(kwargs)
            return result
        return call


def test_listen_strips_codec_from_type():
    client = Client()
    assert Sarvam(client).listen(b"x", "audio/webm;codecs=opus", "hi-IN").text == "hi"
    assert client.calls[0]["file"][2] == "audio/webm"
    assert client.calls[0]["language_code"] == "hi-IN"


def test_english_speakers_may_mix_so_language_is_detected():
    client = Client()
    Sarvam(client).listen(b"x", "audio/mp4", "en-IN")
    assert client.calls[0]["language_code"] == "unknown"


def test_unsupported_type():
    with pytest.raises(ValueError):
        Sarvam(Client()).listen(b"x", "text/html", "hi-IN")


def test_speak_returns_bytes():
    assert Sarvam(Client()).speak("hi", "ta-IN") == b"mp3"


def test_errors_become_unavailable():
    sarvam = Sarvam(Client(error=RuntimeError("secret detail")))
    for call in (lambda: sarvam.ask([]), lambda: sarvam.speak("a", "hi-IN"), lambda: sarvam.decide("a", {"a": "?"}),
                 lambda: sarvam.listen(b"x", "audio/mp4", "hi-IN")):
        with pytest.raises(SarvamUnavailable):
            call()


def test_listen_uses_the_verified_model():
    client = Client()
    heard = Sarvam(client).listen(b"x", "Audio/WAV", "ta-IN")
    assert heard.language == "hi-IN"
    assert (client.calls[0]["model"], client.calls[0]["mode"]) == ("saaras:v4", "codemix")
    assert client.calls[0]["file"] == ("audio.wav", b"x", "audio/wav")


def test_unsupported_type_is_never_sent():
    client = Client()
    with pytest.raises(ValueError):
        Sarvam(client).listen(b"x", "video/mp4", "hi-IN")
    assert client.calls == []


def test_ask_sends_a_strict_schema_only_when_given():
    client = Client()
    schema = {"type": "object"}
    assert Sarvam(client).ask([{"role": "user", "content": "hi"}], schema) == "ok"
    Sarvam(client).ask([])
    first, second = client.calls
    assert (first["model"], first["reasoning_effort"], first["temperature"]) == ("sarvam-105b", "none", 0)
    assert "response_format" not in second
    assert first["response_format"]["type"] == "json_schema"
    assert first["response_format"]["json_schema"]["strict"] is True
    assert first["response_format"]["json_schema"]["schema"] == schema


def test_speak_uses_the_verified_voice():
    client = Client()
    Sarvam(client).speak("hi", "ta-IN")
    assert client.calls[0] == dict(text="hi", language_code="ta-IN", model="bulbul:v4-flash",
                                   speaker="shubh_enhi_ads", output_audio_codec="mp3",
                                   request_options={"timeout_in_seconds": 15, "max_retries": 0})


def test_errors_carry_no_detail():
    with pytest.raises(SarvamUnavailable) as caught:
        Sarvam(Client(error=RuntimeError("secret detail"))).ask([])
    assert "secret detail" not in str(caught.value)


def test_connect_reads_the_key_and_sets_a_timeout(monkeypatch):
    made = []
    monkeypatch.setenv("SARVAM_API_KEY", "not-a-real-key")
    monkeypatch.setattr("app.sarvam.SarvamAI", lambda **kwargs: made.append(kwargs))
    assert isinstance(connect(), Sarvam)
    assert made == [{"api_subscription_key": "not-a-real-key", "timeout": 20}]


def test_connect_without_a_key_says_so(monkeypatch):
    monkeypatch.delenv("SARVAM_API_KEY", raising=False)
    with pytest.raises(RuntimeError, match="SARVAM_API_KEY"):
        connect()


def test_nothing_from_the_sdk_stays_attached():
    sarvam = Sarvam(Client(error=RuntimeError("secret detail")))
    for call in (lambda: sarvam.ask([]), lambda: sarvam.speak("a", "hi-IN"), lambda: sarvam.decide("a", {"a": "?"}),
                 lambda: sarvam.listen(b"x", "audio/mp4", "hi-IN")):
        with pytest.raises(SarvamUnavailable) as caught:
            call()
        assert caught.value.__context__ is None and caught.value.__cause__ is None


def test_ask_with_a_time_limit_does_not_retry_past_it():
    client = Client()
    Sarvam(client).ask([], timeout=7.5)
    Sarvam(client).ask([])
    assert client.calls[0]["request_options"] == {"timeout_in_seconds": 7.5, "max_retries": 0}
    assert client.calls[1]["request_options"] == {"max_retries": 0}


def test_listen_is_bounded_and_never_retried():
    client = Client()
    Sarvam(client).listen(b"x", "audio/mp4", "hi-IN")
    assert client.calls[0]["request_options"] == {"timeout_in_seconds": 20, "max_retries": 0}


class Refused(Exception):
    def __init__(self, status_code):
        self.status_code = status_code


@pytest.mark.parametrize("error,retryable", [
    (Refused(429), True), (Refused(500), True), (Refused(503), True),
    (httpx.ReadTimeout("slow"), True), (httpx.ConnectError("no"), True),
    (httpx.RemoteProtocolError("dropped"), True), (Refused(400), False), (Refused(None), False), (RuntimeError(), False)])
def test_busy_errors_say_they_can_be_retried(error, retryable):
    with pytest.raises(SarvamUnavailable) as caught:
        Sarvam(Client(error=error)).ask([])
    assert caught.value.retryable is retryable


def test_ask_can_name_another_model():
    client = Client()
    Sarvam(client).ask([], None, 3, "gemma4")
    assert (client.calls[0]["model"], client.calls[0]["reasoning_effort"]) == ("gemma4", "none")


def test_decide_sends_yes_or_no_questions():
    client = Client()
    assert Sarvam(client).decide({"message": "hi"}, {"a": "One?", "b": "Two?"}) == {"a": 0.9, "b": 0.1}
    assert client.calls == [dict(
        model="sarvam-prism", state={"message": "hi"},
        questions={"a": {"type": "noul", "instructions": "One?"}, "b": {"type": "noul", "instructions": "Two?"}},
        request_options={"timeout_in_seconds": 4, "max_retries": 0})]


@pytest.mark.parametrize("answers", [{}, {"a": NS(noul=None)}, {"a": NS(choice="yes")}, None])
def test_a_missing_decision_is_unavailable(answers):
    client = Client()
    client.decisions = NS(create=lambda **_: NS(answers=answers))
    with pytest.raises(SarvamUnavailable) as caught:
        Sarvam(client).decide("hi", {"a": "One?"})
    assert caught.value.retryable is False


def test_the_real_client_takes_these_requests():
    """Guards against a renamed parameter, which the fake would not notice."""
    sent = []

    def answer(request):
        sent.append(json.loads(request.content))
        return httpx.Response(200, json={"model": "sarvam-prism", "answers": {"a": {"type": "noul", "noul": 0.7}},
                                         "usage": {"input_tokens": 1, "output_tokens": 0}})

    client = SarvamAI(api_subscription_key="fake", httpx_client=httpx.Client(transport=httpx.MockTransport(answer)))
    assert Sarvam(client).decide({"message": "चाय"}, {"a": "Tea?"}) == {"a": 0.7}
    assert sent == [{"model": "sarvam-prism", "state": {"message": "चाय"},
                     "questions": {"a": {"type": "noul", "instructions": "Tea?"}}}]
