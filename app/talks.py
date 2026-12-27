"""The open conversation of each list, and what every request led to."""
import json

from app.chat_memory import extend, recent
from app.database import Gone
from app.entries import Change, Entries, saved_batch
from app.goals import GoalChange
from app.income_book import check_names
from app.history import complete, remember
from app.pots import PotChange
from app.rules import Action, today_india

CANCELLED = {"kind": "cancelled"}
Outcome = tuple[dict | None, tuple[int, list[Change]] | None]  # the result and the batch of a request


def _version(db, list_id: int) -> int:
    row = db.execute("SELECT version FROM talks WHERE list_id=?", (list_id,)).fetchone()
    return row[0] if row else 0


def _edits(db, list_id: int) -> int:
    row = db.execute("SELECT edits FROM lists WHERE id=?", (list_id,)).fetchone()
    if row is None:
        raise Gone(list_id)
    return row[0]


def _put_talk(db, list_id: int, talk: dict | None, answer: str | None = None) -> None:
    """Every write makes a new version, so that a turn already running notices."""
    db.execute("INSERT INTO talks (list_id, version, data, answer) VALUES (?,1,?,?) ON CONFLICT (list_id)"
               " DO UPDATE SET version=talks.version+1, data=excluded.data, answer=excluded.answer",
               (list_id, json.dumps(talk) if talk else None, answer))


def _result(db, list_id: int, request_id: str) -> dict | None:
    row = db.execute("SELECT data FROM results WHERE list_id=? AND request_id=?", (list_id, request_id)).fetchone()
    return json.loads(row[0]) if row else None


class Talks(Entries):
    def get_talk(self, list_id: int) -> dict | None:
        return self.conversation(list_id, None)[0]

    def conversation(self, list_id, now):
        return self.moment(list_id, now)[:2]

    def moment(self, list_id, now):
        """The open question, what was talked about and the number of edits, in one trip to the database."""
        with self._db() as db:
            row = db.execute("SELECT t.data, l.edits FROM lists l LEFT JOIN talks t ON t.list_id=l.id WHERE l.id=?",
                             (list_id,)).fetchone()
        if row is None:
            raise Gone(list_id)
        data = json.loads(row[0]) if row[0] else {}
        turns = recent(data, now) if now else []
        data.pop("_focus", None)
        return (None if data.get("_closed") else data or None), turns, row[1]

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
        with self._change(list_id) as db:
            _put_talk(db, list_id, talk)

    def clear_talk(self, list_id: int) -> None:
        """Drops the open question. What was talked about stays."""
        with self._change(list_id) as db:
            row = db.execute("SELECT data FROM talks WHERE list_id=?", (list_id,)).fetchone()
            focus = json.loads(row[0]).get("_focus") if row and row[0] else None
            _put_talk(db, list_id, {"_closed": True, "_focus": focus} if focus else None)

    def erase_history(self, list_id: int) -> None:
        with self._change(list_id) as db:
            _put_talk(db, list_id, None)
            db.execute("DELETE FROM chat_turns WHERE list_id=?", (list_id,))
            db.execute("DELETE FROM spoken WHERE list_id=? AND kind='speech'", (list_id,))
            # Keep the short-lived retry guard, without any of the conversation.
            db.execute("UPDATE results SET data=? WHERE list_id=?", (json.dumps(CANCELLED), list_id))

    def result(self, list_id: int, request_id: str) -> dict | None:
        with self._db() as db:
            return _result(db, list_id, request_id)

    def outcome(self, list_id: int, request_id: str) -> Outcome:
        """The result and the batch of a request, both as they were at one moment."""
        with self._db() as db:
            # One statement, because on Postgres each statement sees its own moment.
            row = db.execute("SELECT r.data, b.id, b.changes, b.undone, h.id AS past FROM (SELECT 1 AS one) o"
                             " LEFT JOIN results r ON r.list_id=? AND r.request_id=?"
                             " LEFT JOIN batches b ON b.list_id=? AND b.request_id=?"
                             " LEFT JOIN chat_turns h ON h.list_id=? AND h.request_id=?",
                             (list_id, request_id) * 3).fetchone()
        if row["past"] and not row["data"]:
            raise Gone(request_id)
        return json.loads(row["data"]) if row["data"] else None, saved_batch(row, request_id)

    def end_turn(self, list_id: int, request_id: str, version: int, result: dict,
                 talk: dict | None, actions: list[Action], edits: int | None = None,
                 goal: GoalChange | PotChange | None = None, *, details=None, day=None, income=None, habit=None,
                 trace=None) -> Outcome:
        """Saves the changes, the result and the conversation together and returns them, or a cancelled result
        when the conversation moved on since the given version. A finished request stays as it is.
        An answer can be spoken later only if the entries are still at the given number of edits.
        """
        with self._change(list_id) as db:
            # Read after the lock, not with it: on Postgres a waiting statement still sees what was there before.
            row = db.execute("SELECT r.data, t.version, t.data AS prior FROM (SELECT 1 AS one) o"
                             " LEFT JOIN results r ON r.list_id=? AND r.request_id=?"
                             " LEFT JOIN talks t ON t.list_id=?", (list_id, request_id, list_id)).fetchone()
            if row["data"]:
                return json.loads(row["data"]), self._batch(db, list_id, request_id)
            current = (row["version"] or 0) == version
            # Compared first, because an answer that only confirms the change to the goal stays true after it.
            up_to_date = edits is not None and _edits(db, list_id) == edits
            batch = None
            # New expenses stay true whatever else changed in the meantime.
            leaning = goal or any(a.type != "add" for a in actions)
            if current and trace and leaning and trace[2]["revision"] != _edits(db, list_id):
                raise Gone(request_id)
            if current and (actions or goal):
                check_names(db, list_id, actions)
                # _put_talk below already replaces the last answer in this transaction.
                batch = self._apply(db, list_id, actions, request_id, goal, replacing_answer=True)
            if current and income:
                from app.income_turn import finish
                result, talk, batch = finish(self, db, list_id, request_id, result, day, income)
                up_to_date = True
            if current and habit:
                from app.habit_talk import finish as finish_habit
                result, talk, batch = finish_habit(self, db, list_id, request_id, result, day, habit)
                details = {key: result[field] for key, field in (("habit", "habit"), ("try", "attempt")) if field in result}
                up_to_date = True
            kept = result if current else CANCELLED
            if current:
                if trace:
                    details = {**(details or {}), "language": trace[1]}
                    if "was" in trace[2]:
                        details["try_was"] = trace[2]["was"]
                    prior = json.loads(row["prior"]) if row["prior"] else {}
                    talk = extend(prior, trace, result, batch, details, goal, talk)
                remember(db, list_id, request_id, result, batch, details or {}, day)
                _put_talk(db, list_id, talk, result.get("answer") if up_to_date else None)
            db.execute("INSERT INTO results (list_id, request_id, day, data) VALUES (?,?,?,?)",
                       (list_id, request_id, today_india().isoformat(), json.dumps(kept)))
        return kept, batch

    def add_answer(self, list_id: int, request_id: str, version: int, answer: str, edits: int, details=None) -> None:
        """Completes a saved result. It can be spoken only if nothing happened since."""
        with self._change(list_id) as db:
            previous = _result(db, list_id, request_id)
            if not previous or previous == CANCELLED:
                return
            complete(db, list_id, request_id, answer, details or {})
            result = {**previous, "answer": answer}
            db.execute("UPDATE results SET data=? WHERE list_id=? AND request_id=?",
                       (json.dumps(result), list_id, request_id))
            if _edits(db, list_id) == edits:
                db.execute("UPDATE talks SET answer=? WHERE list_id=? AND version=?", (answer, list_id, version))
