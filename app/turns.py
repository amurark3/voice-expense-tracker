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


class Work:
    def __init__(self):
        self._guard = threading.Lock()
        self._slots = threading.Semaphore(AT_ONCE)
        self._busy = set()

    @contextmanager
    def one(self, kind: str, list_id: int):
        """Refuses at once instead of waiting, because waiting would hold a thread."""
        with self._guard:
            if (kind, list_id) in self._busy:
                raise ApiError("busy")
            if not self._slots.acquire(blocking=False):
                raise ApiError("unavailable")
            self._busy.add((kind, list_id))
        try:
            yield
        finally:
            with self._guard:
                self._busy.discard((kind, list_id))
                self._slots.release()


def take_turn(work: Work, caller: Caller, request_id: str, hear: Callable[[], str]) -> Result:
    """Answers a re-sent request from what is stored, so it costs and saves nothing twice."""
    before = repeated(caller.store, caller.list_id, request_id)
    if before:
        return before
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
