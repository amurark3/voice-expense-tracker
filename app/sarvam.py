"""Every call to Sarvam goes through here, so tests can use a fake."""
import base64
import os
from contextlib import contextmanager
from dataclasses import dataclass

from sarvamai import SarvamAI

TIMEOUT_SECONDS = 20
LISTEN_MODEL = "saaras:v4"
CHAT_MODEL = "sarvam-105b"
VOICE_MODEL = "bulbul:v4-flash"
SPEAKER = "shubh_enhi_ads"
MAX_TOKENS = 2000
AUDIO_TYPES = {"audio/webm": "webm", "audio/mp4": "mp4", "audio/mpeg": "mp3",
               "audio/wav": "wav", "audio/ogg": "ogg", "audio/aac": "aac"}


class SarvamUnavailable(Exception):
    """Sarvam failed, was slow or refused. Carries no transcript or key."""


@dataclass(frozen=True)
class Heard:
    text: str
    language: str


@contextmanager
def _calling(what: str):
    try:
        yield
    except Exception as error:
        raise SarvamUnavailable(f"{what}: {type(error).__name__}") from None


class Sarvam:
    def __init__(self, client):
        self.client = client

    def listen(self, audio: bytes, content_type: str, language: str) -> Heard:
        mime = content_type.split(";")[0].strip().lower()
        if mime not in AUDIO_TYPES:
            raise ValueError("unsupported audio type")
        # English speakers in India often mix languages, so let Sarvam detect it.
        spoken = "unknown" if language == "en-IN" else language
        with _calling("listen"):
            reply = self.client.speech_to_text.transcribe(
                file=(f"audio.{AUDIO_TYPES[mime]}", audio, mime),
                model=LISTEN_MODEL, mode="codemix", language_code=spoken)
            return Heard((reply.transcript or "").strip(), reply.language_code or language)

    def ask(self, messages: list[dict], schema: dict | None = None) -> str:
        extra = {}
        if schema is not None:
            extra["response_format"] = {
                "type": "json_schema",
                "json_schema": {"name": "reply", "strict": True, "schema": schema}}
        with _calling("ask"):
            reply = self.client.chat.completions_v2(
                model=CHAT_MODEL, messages=messages, reasoning_effort="none",
                temperature=0, max_tokens=MAX_TOKENS, **extra)
            return reply.choices[0].message.content

    def speak(self, text: str, language: str) -> bytes:
        with _calling("speak"):
            reply = self.client.text_to_speech.convert(
                text=text, language_code=language, model=VOICE_MODEL,
                speaker=SPEAKER, output_audio_codec="mp3")
            return base64.b64decode(reply.audios[0])


def connect() -> Sarvam:
    key = os.environ.get("SARVAM_API_KEY")
    if not key:
        raise RuntimeError("SARVAM_API_KEY is not set")
    return Sarvam(SarvamAI(api_subscription_key=key, timeout=TIMEOUT_SECONDS))
