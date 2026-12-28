"""Every call to Sarvam goes through here, so tests can use a fake."""
import base64
import os
from collections.abc import Callable
from dataclasses import dataclass

import httpx
from sarvamai import SarvamAI

from app.i18n import spoken

TIMEOUT_SECONDS = 20
LISTEN_SECONDS = 20
SPEAK_SECONDS = 15
DECIDE_SECONDS = 4
LISTEN_MODEL = "saaras:v4"
MAIN_MODEL = "gemma4"
BACKUP_MODEL = "sarvam-105b"
DECISION_MODEL = "sarvam-prism"
VOICE_MODEL = "bulbul:v4-flash"
SPEAKER = "shubh_enhi_ads"
MAX_TOKENS = 2000
PASSING = (httpx.TimeoutException, httpx.NetworkError, httpx.RemoteProtocolError)
AUDIO_TYPES = {"audio/webm": "webm", "audio/mp4": "mp4", "audio/mpeg": "mp3",
               "audio/wav": "wav", "audio/ogg": "ogg", "audio/aac": "aac"}


class SarvamUnavailable(Exception):
    """Sarvam failed, was slow or refused. Carries no transcript or key."""

    def __init__(self, message: str, retryable: bool = False):
        super().__init__(message)
        self.retryable = retryable


@dataclass(frozen=True)
class Heard:
    text: str
    language: str


def _once(seconds: float | None) -> dict:
    """No SDK retries: they can sleep past any time limit and drop the fields sent with a recording."""
    limit = {} if seconds is None else {"timeout_in_seconds": seconds}
    return {**limit, "max_retries": 0}


def _calling(what: str, call: Callable):
    try:
        return call()
    except Exception as error:
        failure = type(error).__name__
        status = getattr(error, "status_code", None)
        passing = isinstance(error, PASSING) or status is not None and (status == 429 or 500 <= status < 600)
    # Raised out here so that nothing from the SDK, which may hold speech, stays attached.
    raise SarvamUnavailable(f"{what}: {failure}", retryable=passing)


class Sarvam:
    def __init__(self, client):
        self.client = client

    def listen(self, audio: bytes, content_type: str, language: str) -> Heard:
        mime = content_type.split(";")[0].strip().lower()
        if mime not in AUDIO_TYPES:
            raise ValueError("unsupported audio type")
        # English speakers in India often mix languages, so let Sarvam detect it.
        heard_as = "unknown" if language == "en-IN" else spoken(language)

        def call() -> Heard:
            reply = self.client.speech_to_text.transcribe(
                file=(f"audio.{AUDIO_TYPES[mime]}", audio, mime),
                model=LISTEN_MODEL, mode="codemix", language_code=heard_as,
                request_options=_once(LISTEN_SECONDS))
            return Heard((reply.transcript or "").strip(), reply.language_code or language)

        return _calling("listen", call)

    # The translation tool relies on the default model, which is made for Indian languages.
    def ask(self, messages: list[dict], schema: dict | None = None, timeout: float | None = None,
            model: str = BACKUP_MODEL) -> str:
        extra = {"request_options": _once(timeout)}
        if schema is not None:
            extra["response_format"] = {
                "type": "json_schema",
                "json_schema": {"name": "reply", "strict": True, "schema": schema}}

        def call() -> str:
            reply = self.client.chat.completions_v2(
                model=model, messages=messages, reasoning_effort="none",
                temperature=0, max_tokens=MAX_TOKENS, **extra)
            return reply.choices[0].message.content

        return _calling("ask", call)

    def decide(self, state: str | dict, questions: dict[str, str]) -> dict[str, float]:
        """How likely the answer to each yes/no question about the state is yes, from 0 to 1."""
        asked = {key: {"type": "noul", "instructions": question} for key, question in questions.items()}

        def call() -> dict[str, float]:
            reply = self.client.decisions.create(
                model=DECISION_MODEL, state=state, questions=asked, request_options=_once(DECIDE_SECONDS))
            return {key: float(reply.answers[key].noul) for key in questions}

        return _calling("decide", call)

    def speak(self, text: str, language: str) -> bytes:
        def call() -> bytes:
            reply = self.client.text_to_speech.convert(
                text=text, language_code=spoken(language), model=VOICE_MODEL,
                speaker=SPEAKER, output_audio_codec="mp3", request_options=_once(SPEAK_SECONDS))
            return base64.b64decode(reply.audios[0])

        return _calling("speak", call)


def connect() -> Sarvam:
    key = os.environ.get("SARVAM_API_KEY")
    if not key:
        raise RuntimeError("SARVAM_API_KEY is not set")
    return Sarvam(SarvamAI(api_subscription_key=key, timeout=TIMEOUT_SECONDS))
