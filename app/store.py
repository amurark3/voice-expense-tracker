"""SQLite storage. Every read and write is limited to one list."""
import hashlib
import json
import os
import secrets
import sqlite3
from contextlib import contextmanager
from dataclasses import asdict, dataclass, replace
from datetime import date

from app.rules import CATEGORIES, Action
from app.schema import SCHEMA


class Gone(KeyError):
    """Not in this list, or a request whose changes were undone."""


class UndoConflict(Exception):
    """The entry changed after the batch being undone."""


@dataclass(frozen=True)
class Entry:
    id: int
    list_id: int
    item: str
    amount_paise: int
    category: str
    day: date
    by_user: bool
    version: int
    chosen: int = 0  # id of the batch in which the user last chose the category


@dataclass(frozen=True)
class Change:
    before: Entry | None
    after: Entry | None


def _entry(row) -> Entry:
    data = dict(row)
    return Entry(**{**data, "day": date.fromisoformat(data["day"]), "by_user": bool(data["by_user"])})


def _dump(changes: list[Change]) -> str:
    return json.dumps([asdict(c) for c in changes], default=str)


def _load(text: str) -> list[Change]:
    return [Change(*(_entry(c[side]) if c[side] else None for side in ("before", "after")))
            for c in json.loads(text)]


def _net(changes: list[Change]) -> list[Change]:
    """One change per entry: its state before the batch and after it."""
    net: dict[int, Change] = {}
    for change in changes:
        key = (change.before or change.after).id
        before = net[key].before if key in net else change.before
        net[key] = Change(before, change.after)
    return list(net.values())


def _hash(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def _put(db, entry: Entry) -> None:
    db.execute(
        "INSERT OR REPLACE INTO entries (id, list_id, item, amount_paise, category, day, by_user, version, chosen)"
        " VALUES (?,?,?,?,?,?,?,?,?)",
        (entry.id, entry.list_id, entry.item, entry.amount_paise, entry.category,
         entry.day.isoformat(), int(entry.by_user), entry.version, entry.chosen))


def _find(db, list_id: int, entry_id: int) -> Entry:
    row = db.execute("SELECT * FROM entries WHERE id=? AND list_id=?", (entry_id, list_id)).fetchone()
    if row is None:
        raise Gone(entry_id)
    return _entry(row)


class Store:
    def __init__(self, path: str):
        self.path = path
        folder = os.path.dirname(path)
        if folder:
            os.makedirs(folder, exist_ok=True)
        with self._db() as db:
            db.executescript(SCHEMA)
            db.execute("PRAGMA journal_mode=WAL")

    @contextmanager
    def _db(self, write: bool = False):
        db = sqlite3.connect(self.path, timeout=10, isolation_level=None)
        db.row_factory = sqlite3.Row
        try:
            if write:
                db.execute("BEGIN IMMEDIATE")
            yield db
            if write:
                db.execute("COMMIT")
        except BaseException:
            if db.in_transaction:
                db.execute("ROLLBACK")
            raise
        finally:
            db.close()

    # Visitors

    def create_visitor(self, language: str) -> tuple[str, int]:
        token = secrets.token_urlsafe(32)
        with self._db(write=True) as db:
            list_id = db.execute("INSERT INTO lists (language) VALUES (?)", (language,)).lastrowid
            db.execute("INSERT INTO visitors VALUES (?,?)", (_hash(token), list_id))
        return token, list_id

    def visitor(self, token: str) -> tuple[int, str] | None:
        with self._db() as db:
            row = db.execute("SELECT l.id, l.language FROM visitors v JOIN lists l ON l.id=v.list_id"
                             " WHERE v.token_hash=?", (_hash(token),)).fetchone()
        return tuple(row) if row else None

    def set_language(self, list_id: int, language: str) -> None:
        with self._db(write=True) as db:
            db.execute("UPDATE lists SET language=? WHERE id=?", (language, list_id))

    # Entries

    def entries(self, list_id: int, since: date, limit: int = 500) -> list[Entry]:
        with self._db() as db:
            rows = db.execute("SELECT * FROM entries WHERE list_id=? AND day>=?"
                              " ORDER BY day DESC, id DESC LIMIT ?",
                              (list_id, since.isoformat(), limit)).fetchall()
        return [_entry(r) for r in rows]

    def entries_between(self, list_id: int, start: date, end: date) -> list[Entry]:
        """Every entry in the range, both ends included."""
        with self._db() as db:
            rows = db.execute("SELECT * FROM entries WHERE list_id=? AND day BETWEEN ? AND ?"
                              " ORDER BY day DESC, id DESC",
                              (list_id, start.isoformat(), end.isoformat())).fetchall()
        return [_entry(r) for r in rows]

    def customs(self, list_id: int) -> list[str]:
        with self._db() as db:
            rows = db.execute("SELECT category FROM entries WHERE list_id=? GROUP BY category"
                              " ORDER BY MAX(id) DESC", (list_id,)).fetchall()
        return [r[0] for r in rows if r[0] not in CATEGORIES][:30]

    def learned(self, list_id: int) -> dict[str, str]:
        """Item -> category, for items whose category the user chose. Latest wins."""
        with self._db() as db:
            rows = db.execute("SELECT item, category FROM entries WHERE list_id=? AND by_user=1"
                              " ORDER BY chosen DESC, id DESC LIMIT 100", (list_id,)).fetchall()
        return {r["item"].casefold(): r["category"] for r in reversed(rows)}

    def apply(self, list_id: int, actions: list[Action], request_id: str) -> tuple[int, list[Change]]:
        with self._db(write=True) as db:
            done = self._batch(db, list_id, request_id)
            if done:
                return done
            batch_id = db.execute("INSERT INTO batches (list_id, request_id, changes) VALUES (?,?,'[]')",
                                  (list_id, request_id)).lastrowid
            changes = [self._apply_one(db, list_id, a, batch_id) for a in actions]
            db.execute("UPDATE batches SET changes=? WHERE id=?", (_dump(changes), batch_id))
        return batch_id, changes

    @staticmethod
    def _apply_one(db, list_id: int, action: Action, batch_id: int) -> Change:
        if action.type == "add":
            new_id = db.execute(
                "INSERT INTO entries (list_id, item, amount_paise, category, day, by_user, version, chosen)"
                " VALUES (?,?,?,?,?,?,1,?)",
                (list_id, action.item, action.amount_paise, action.category,
                 action.day.isoformat(), int(action.by_user), batch_id if action.by_user else 0)).lastrowid
            return Change(None, _find(db, list_id, new_id))
        before = _find(db, list_id, action.entry_id)
        if action.type == "delete":
            db.execute("DELETE FROM entries WHERE id=?", (before.id,))
            return Change(before, None)
        updates = {k: v for k, v in (("item", action.item), ("amount_paise", action.amount_paise),
                                     ("category", action.category), ("day", action.day)) if v is not None}
        if action.category is not None and (action.by_user or action.category != before.category):
            updates = {**updates, "by_user": action.by_user, "chosen": batch_id if action.by_user else 0}
        after = replace(before, **updates, version=before.version + 1)
        _put(db, after)
        return Change(before, after)

    @staticmethod
    def _batch(db, list_id: int, request_id: str):
        row = db.execute("SELECT id, changes, undone FROM batches WHERE list_id=? AND request_id=?",
                         (list_id, request_id)).fetchone()
        if row and row["undone"]:
            raise Gone(request_id)
        return (row["id"], _load(row["changes"])) if row else None

    def batch(self, list_id: int, request_id: str) -> tuple[int, list[Change]] | None:
        with self._db() as db:
            return self._batch(db, list_id, request_id)

    def undo(self, list_id: int, batch_id: int) -> None:
        with self._db(write=True) as db:
            row = db.execute("SELECT changes, undone FROM batches WHERE id=? AND list_id=?",
                             (batch_id, list_id)).fetchone()
            if row is None:
                raise Gone(batch_id)
            if row["undone"]:
                return
            for change in _net(_load(row["changes"])):
                self._undo_one(db, list_id, change)
            db.execute("UPDATE batches SET undone=1 WHERE id=?", (batch_id,))

    @staticmethod
    def _undo_one(db, list_id: int, change: Change) -> None:
        if change.before is None and change.after is None:
            return
        if change.after is None:
            _put(db, replace(change.before, version=change.before.version + 1))
            return
        try:
            current = _find(db, list_id, change.after.id)
        except Gone as error:
            raise UndoConflict from error
        if current.version != change.after.version:
            raise UndoConflict
        if change.before is None:
            db.execute("DELETE FROM entries WHERE id=?", (current.id,))
        else:
            _put(db, replace(change.before, version=current.version + 1))

    # Open conversation

    def get_talk(self, list_id: int) -> dict | None:
        with self._db() as db:
            row = db.execute("SELECT data FROM talks WHERE list_id=?", (list_id,)).fetchone()
        return json.loads(row[0]) if row else None

    def set_talk(self, list_id: int, talk: dict) -> None:
        with self._db(write=True) as db:
            db.execute("INSERT OR REPLACE INTO talks VALUES (?,?)", (list_id, json.dumps(talk)))

    def clear_talk(self, list_id: int) -> None:
        with self._db(write=True) as db:
            db.execute("DELETE FROM talks WHERE list_id=?", (list_id,))

    # Limits and saved summaries

    def use(self, kind: str, key: str, day: date, limit: int) -> bool:
        return self.use_all([(kind, key, limit)], day)

    def use_all(self, limits: list[tuple[str, str, int]], day: date,
                request: str | None = None, tries: int = 3) -> bool:
        """Counts one use against every (kind, key, limit), or against none when one is full.

        A request already counted is free, but may only be tried a few times.
        """
        with self._db(write=True) as db:
            seen = self._used(db, "request", request, day) if request else 0
            full = any(self._used(db, kind, key, day) >= limit for kind, key, limit in limits)
            if seen >= tries or (full and not seen):
                return False
            counted = [] if seen else [(kind, key) for kind, key, _ in limits]
            for kind, key in [*counted, *([("request", request)] if request else [])]:
                db.execute("INSERT INTO usage VALUES (?,?,?,1) ON CONFLICT DO UPDATE SET count=count+1",
                           (kind, key, day.isoformat()))
        return True

    @staticmethod
    def _used(db, kind: str, key: str, day: date) -> int:
        row = db.execute("SELECT count FROM usage WHERE kind=? AND key=? AND day=?",
                         (kind, key, day.isoformat())).fetchone()
        return row[0] if row else 0

    def daily_key(self, day: date) -> bytes:
        """A random key for this day. Earlier ones are deleted, so old hashes cannot be traced back."""
        with self._db(write=True) as db:
            db.execute("DELETE FROM daily_keys WHERE day<>?", (day.isoformat(),))
            db.execute("INSERT OR IGNORE INTO daily_keys VALUES (?,?)", (day.isoformat(), secrets.token_bytes(32)))
            return db.execute("SELECT key FROM daily_keys").fetchone()[0]

    def saved_summary(self, list_id: int, facts_hash: str) -> tuple[str, bytes] | None:
        with self._db() as db:
            row = db.execute("SELECT text, audio FROM summaries WHERE list_id=? AND facts_hash=?",
                             (list_id, facts_hash)).fetchone()
        return tuple(row) if row else None

    def save_summary(self, list_id: int, facts_hash: str, text: str, audio: bytes) -> None:
        with self._db(write=True) as db:
            db.execute("INSERT OR REPLACE INTO summaries VALUES (?,?,?,?)", (list_id, facts_hash, text, audio))
