"""Requests the API tests make, and a Sarvam that can be held up."""
import sqlite3
import threading

from tests.fakes import FakeSarvam

BASE = "https://testserver"


def join(client, language="hi-IN"):
    response = client.put("/api/settings", json={"language": language})
    assert response.status_code == 200
    return response


def record(client, request="r1", audio=b"sound", kind="audio/webm;codecs=opus"):
    return client.post("/api/recordings", files={"audio": ("a", audio, kind)}, data={"request_id": request})


def write(client, text="chai 40", request="t1"):
    return client.post("/api/sentences", json={"text": text, "request_id": request})


def code(response, status):
    body = response.json()
    assert (response.status_code, body["success"], body["data"]) == (status, False, None)
    return body["error"]["code"]


class BlockedSarvam(FakeSarvam):
    """Holds every call of the named kinds until released, like a slow Sarvam."""

    def __init__(self, *kinds, **options):
        super().__init__(**options)
        self.kinds, self.entered, self.gate = kinds, threading.Semaphore(0), threading.Event()

    def _wait(self, kind):
        if kind in self.kinds:
            self.entered.release()
            assert self.gate.wait(5), "never released"

    def wait_for(self, calls=1):
        assert all(self.entered.acquire(timeout=5) for _ in range(calls))

    def listen(self, *args):
        self._wait("listen")
        return super().listen(*args)

    def ask(self, *args):
        self._wait("ask")
        return super().ask(*args)

    def speak(self, *args):
        self._wait("speak")
        return super().speak(*args)


def usage(path, kind):
    """How much of a limit is used, over all keys."""
    with sqlite3.connect(path) as db:
        return db.execute("SELECT COALESCE(SUM(count), 0) FROM usage WHERE kind=?", (kind,)).fetchone()[0]
