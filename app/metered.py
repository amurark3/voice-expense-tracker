"""Stops every use of Sarvam once the whole app has made its number of requests for the day."""
from app.rules import today_india
from app.sarvam import BACKUP_MODEL, Heard, SarvamUnavailable

SPARING = 2, 3  # the part of the day's requests that may be used up before the less important ones stop


class CallsUsedUp(SarvamUnavailable):
    """Handled like an outage everywhere, but reported as a limit."""


class Metered:
    def __init__(self, sarvam, store, per_day: int):
        self._sarvam, self._store, self._per_day = sarvam, store, per_day

    def sparing(self) -> "Metered":
        """For what is only nice to have. It counts on the same number, but stops earlier."""
        part, whole = SPARING
        return Metered(self._sarvam, self._store, self._per_day * part // whole)

    def _count(self) -> None:
        if not self._store.use("sarvam", "", today_india(), self._per_day):
            raise CallsUsedUp("calls")

    def document(self, call):
        self._count()
        return call(self._sarvam.client)

    def listen(self, audio: bytes, content_type: str, language: str) -> Heard:
        self._count()
        return self._sarvam.listen(audio, content_type, language)

    def ask(self, messages: list[dict], schema: dict | None = None, timeout: float | None = None,
            model: str = BACKUP_MODEL) -> str:
        self._count()
        return self._sarvam.ask(messages, schema, timeout, model)

    def decide(self, state: str | dict, questions: dict[str, str]) -> dict[str, float]:
        self._count()
        return self._sarvam.decide(state, questions)

    def speak(self, text: str, language: str) -> bytes:
        self._count()
        return self._sarvam.speak(text, language)
