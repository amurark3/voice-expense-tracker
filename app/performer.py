"""The story voice, which acts a text out instead of only reading it. Its model comes from the settings."""
import base64
import logging
import time
from collections.abc import Callable

from app.metered import CallsUsedUp
from app.rules import today_india
from app.sarvam import SarvamUnavailable

# It is slower than the usual voice. The page waits 60 seconds, and the usual voice may still need its 15.
SECONDS = 40
REST_SECONDS = 60 * 60
REFUSALS = {401, 403, 404, 422}
# A man's voice each time. Malayalam and Odia have none of their own, so a neighbouring language lends one.
VOICES = {
    "hi-IN": "ashok_hi_character", "bn-IN": "arnab_bn_conversation", "ta-IN": "gokul_ta_narration",
    "te-IN": "tarun_te_narration", "mr-IN": "mukul_mr_stories", "gu-IN": "bhavik_gu_conversation",
    "kn-IN": "chetan_kn_conversation", "ml-IN": "gokul_ta_narration", "pa-IN": "anand_pa_conversation",
    "od-IN": "arnab_bn_conversation", "en-IN": "girish_en_documentary"}

log = logging.getLogger("expenses")


class Performer:
    def __init__(self, client, model: str, store, per_day: int, clock: Callable[[], float] = time.monotonic):
        self._client, self._model = client, model
        self._store, self._per_day = store, per_day
        self._clock, self._rests_until = clock, float("-inf")

    @property
    def ready(self) -> bool:
        """False for an hour after a refusal, so that nobody waits for nothing."""
        return self._clock() >= self._rests_until

    def perform(self, text: str, language: str) -> bytes:
        if not self.ready:
            raise SarvamUnavailable("story: resting")
        # The same count as every other request to Sarvam.
        if not self._store.use("sarvam", "", today_india(), self._per_day):
            raise CallsUsedUp("calls")
        try:
            return self._convert(text, language)
        except Exception as error:
            failure, status = type(error).__name__, getattr(error, "status_code", None)
        if status in REFUSALS:
            self._rests_until = self._clock() + REST_SECONDS
            log.warning("the story voice refused with %s and now rests for an hour", status)
        # Raised out here so that nothing from the SDK, which may hold the story, stays attached.
        raise SarvamUnavailable(f"story: {failure}")

    def _convert(self, text: str, language: str) -> bytes:
        reply = self._client.text_to_speech.convert(
            text=text, language_code=language, model=self._model, speaker=VOICES[language],
            output_audio_codec="mp3", request_options={"timeout_in_seconds": SECONDS, "max_retries": 0})
        audio = base64.b64decode(reply.audios[0])
        if not audio:
            raise ValueError("no sound")
        warnings = getattr(reply, "warnings", None)
        if warnings:
            log.warning("the story voice gave warnings (%d) on request %s",
                        len(warnings), getattr(reply, "request_id", None))
        return audio


def connect(settings, store, client) -> Performer | None:
    """None when no story voice is set, and the plain summary is used."""
    if not settings.story_voice_model:
        return None
    return Performer(client, settings.story_voice_model, store, settings.sarvam_calls_per_day)
