"""The open conversation of each list, and what every request led to."""
import json

from app.entries import Change, Entries
from app.rules import Action, today_india

CANCELLED = {"kind": "cancelled"}


def _version(db, list_id: int) -> int:
    row = db.execute("SELECT version FROM talks WHERE list_id=?", (list_id,)).fetchone()
    return row[0] if row else 0


def _edits(db, list_id: int) -> int:
    return db.execute("SELECT edits FROM lists WHERE id=?", (list_id,)).fetchone()[0]


def _put_talk(db, list_id: int, talk: dict | None, answer: str | None = None) -> None:
    """Every write makes a new version, so that a turn already running notices."""
    db.execute("INSERT INTO talks (list_id, version, data, answer) VALUES (?,?,?,?) ON CONFLICT (list_id)"
               " DO UPDATE SET version=excluded.version, data=excluded.data, answer=excluded.answer",
               (list_id, _version(db, list_id) + 1, json.dumps(talk) if talk else None, answer))


def _result(db, list_id: int, request_id: str) -> dict | None:
    row = db.execute("SELECT data FROM results WHERE list_id=? AND request_id=?", (list_id, request_id)).fetchone()
    return json.loads(row[0]) if row else None


class Talks(Entries):
    def get_talk(self, list_id: int) -> dict | None:
        with self._db() as db:
            row = db.execute("SELECT data FROM talks WHERE list_id=?", (list_id,)).fetchone()
        return json.loads(row[0]) if row and row[0] else None

    def talk_version(self, list_id: int) -> int:
        with self._db() as db:
            return _version(db, list_id)

    def edits(self, list_id: int) -> int:
        """Goes up with every change to the entries."""
        with self._db() as db:
            return _edits(db, list_id)

    def last_answer(self, list_id: int) -> str | None:
        """The latest answer, unless something happened since."""
        with self._db() as db:
            row = db.execute("SELECT answer FROM talks WHERE list_id=?", (list_id,)).fetchone()
        return row[0] if row else None

    def set_talk(self, list_id: int, talk: dict) -> None:
        with self._db(write=True) as db:
            _put_talk(db, list_id, talk)

    def clear_talk(self, list_id: int) -> None:
        with self._db(write=True) as db:
            _put_talk(db, list_id, None)

    def result(self, list_id: int, request_id: str) -> dict | None:
        with self._db() as db:
            return _result(db, list_id, request_id)

    def outcome(self, list_id: int, request_id: str) -> tuple[dict | None, tuple[int, list[Change]] | None]:
        """The result and the batch of a request, both as they were at one moment."""
        with self._db() as db:
            db.execute("BEGIN")
            return _result(db, list_id, request_id), self._batch(db, list_id, request_id)

    def end_turn(self, list_id: int, request_id: str, version: int, result: dict,
                 talk: dict | None, actions: list[Action], edits: int | None = None) -> None:
        """Saves the changes, the result and the conversation together, or a cancelled result
        when the conversation moved on since the given version. A finished request stays as it is.
        An answer can be spoken later only if the entries are still at the given number of edits.
        """
        with self._db(write=True) as db:
            if _result(db, list_id, request_id):
                return
            current = _version(db, list_id) == version
            if current and actions:
                self._apply(db, list_id, actions, request_id)
            if current:
                _put_talk(db, list_id, talk, result.get("answer") if _edits(db, list_id) == edits else None)
            db.execute("INSERT INTO results (list_id, request_id, day, data) VALUES (?,?,?,?)",
                       (list_id, request_id, today_india().isoformat(), json.dumps(result if current else CANCELLED)))

    def add_answer(self, list_id: int, request_id: str, version: int, answer: str, edits: int) -> None:
        """Completes a saved result. It can be spoken only if nothing happened since."""
        with self._db(write=True) as db:
            result = {**_result(db, list_id, request_id), "answer": answer}
            db.execute("UPDATE results SET data=? WHERE list_id=? AND request_id=?",
                       (json.dumps(result), list_id, request_id))
            if _edits(db, list_id) == edits:
                db.execute("UPDATE talks SET answer=? WHERE list_id=? AND version=?", (answer, list_id, version))
