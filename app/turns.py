"""Keeps slow work with Sarvam in bounds: one thing at a time per visitor, and room for everyone else."""
import threading
from collections.abc import Callable
from contextlib import contextmanager

from app.caller import Caller
from app.errors import ApiError
from app.limits import allow_retry, count
from app.recording import Result, handle, repeated
from app.sarvam import SarvamUnavailable

# Requests share 40 threads. The rest stay free for reading and editing.
AT_ONCE = 20
# Beside those 20, so that names and insights, which nobody waits for, never keep an expense from being saved.
NAMES_AT_ONCE = 5
INSIGHTS_AT_ONCE = 5


class Work:
    def __init__(self):
        self._guard = threading.Lock()
        self._slots = threading.Semaphore(AT_ONCE)
        self._few = {"names": threading.Semaphore(NAMES_AT_ONCE),
                     "insights": threading.Semaphore(INSIGHTS_AT_ONCE)}
        self._busy = set()

    @contextmanager
    def one(self, kind: str, who: int | str):
        """Refuses at once instead of waiting, because waiting would hold a thread."""
        slots = self._few.get(kind, self._slots)
        with self._guard:
            if (kind, who) in self._busy:
                raise ApiError("busy")
            if not slots.acquire(blocking=False):
                raise ApiError("unavailable")
            self._busy.add((kind, who))
        try:
            yield
        finally:
            with self._guard:
                self._busy.discard((kind, who))
                slots.release()


def take_turn(work: Work, caller: Caller, request_id: str, hear: Callable[[], str]) -> Result:
    """Answers a re-sent request from what is stored, so it costs and saves nothing twice."""
    with work.one("turn", caller.list_id):
        # Read before listening, so that a cancel from here on stops this turn.
        version = caller.store.talk_version(caller.list_id)
        before = repeated(caller.store, caller.list_id, request_id)
        if before:
            return before
        count(caller, "recording", caller.settings.recordings_per_day, request_id)
        try:
            text = hear()
            if not any(map(str.isalnum, text)):
                raise ApiError("not_heard")
            return handle(caller.store, caller.sarvam, caller.list_id, text, caller.language,
                          request_id, caller.now, version)
        except SarvamUnavailable:
            allow_retry(caller, request_id)
            raise
