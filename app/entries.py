"""Expenses, and the batches of changes made to them."""
import json
from dataclasses import asdict, dataclass, replace
from datetime import date

from app.database import Database, Gone
from app.money_tables import undo_money
from app.income_book import note as income_note
from app.goals import GoalChange, change_goal, undo_goal
from app.pots import POT_QUERY, PotChange, change_pot, pot_args, read_pot, undo_pot
from app.rules import CATEGORIES, Action, today_india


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


@dataclass(frozen=True)
class Month:
    entries: list[Entry]  # the latest first, no more than asked for
    days: dict[str, int]  # paise
    categories: dict[str, int]
    before: dict[str, int]  # paise by day, in the range compared with
    earliest: date | None  # of the whole list


# One statement, so that the totals and the entries always belong to the same moment.
_MONTH = """
WITH chosen AS (SELECT * FROM entries WHERE list_id=? AND day BETWEEN ? AND ?),
latest AS (SELECT * FROM chosen ORDER BY day DESC, id DESC LIMIT ?)
SELECT 'entry' AS part, id, list_id, item, amount_paise, category, CAST(day AS TEXT) AS day, by_user, version, chosen
  FROM latest
UNION ALL SELECT 'day', 0, 0, '', CAST(SUM(amount_paise) AS BIGINT), '', CAST(day AS TEXT), 0, 0, 0
  FROM chosen GROUP BY day
UNION ALL SELECT 'category', 0, 0, '', CAST(SUM(amount_paise) AS BIGINT), category, '', 0, 0, 0
  FROM chosen GROUP BY category
UNION ALL SELECT 'before', 0, 0, '', CAST(SUM(amount_paise) AS BIGINT), '', CAST(day AS TEXT), 0, 0, 0
  FROM entries WHERE list_id=? AND day BETWEEN ? AND ? GROUP BY day
UNION ALL SELECT 'earliest', 0, 0, '', 0, '', CAST(MIN(day) AS TEXT), 0, 0, 0
  FROM entries WHERE list_id=?
"""


def _entry(row) -> Entry:
    data = dict(row)
    return Entry(**{**data, "day": date.fromisoformat(data["day"]), "by_user": bool(data["by_user"])})


def _dump(changes: list[Change], *notes: dict) -> str:
    """notes: what happened to the savings goal."""
    return json.dumps([*(asdict(c) for c in changes), *notes], default=str)


def _load(text: str) -> list[Change]:
    return [Change(*(_entry(c[side]) if c[side] else None for side in ("before", "after")))
            for c in json.loads(text) if "goal" not in c and "pot" not in c and "income" not in c]


def _goal_notes(text: str) -> list[dict]:
    return [c["goal"] for c in json.loads(text) if "goal" in c]


def saved_batch(row, request_id: str) -> tuple[int, list[Change]] | None:
    if row["undone"]:
        raise Gone(request_id)
    return (row["id"], _load(row["changes"])) if row["id"] else None


def _net(changes: list[Change]) -> list[Change]:
    """One change per entry: its state before the batch and after it."""
    net: dict[int, Change] = {}
    for change in changes:
        key = (change.before or change.after).id
        before = net[key].before if key in net else change.before
        net[key] = Change(before, change.after)
    return list(net.values())


def _put(db, entry: Entry) -> None:
    db.execute(
        "INSERT INTO entries (id, list_id, item, amount_paise, category, day, by_user, version, chosen)"
        " VALUES (?,?,?,?,?,?,?,?,?) ON CONFLICT (id) DO UPDATE SET item=excluded.item,"
        " amount_paise=excluded.amount_paise, category=excluded.category, day=excluded.day,"
        " by_user=excluded.by_user, version=excluded.version, chosen=excluded.chosen",
        (entry.id, entry.list_id, entry.item, entry.amount_paise, entry.category,
         entry.day.isoformat(), int(entry.by_user), entry.version, entry.chosen))


def _find(db, list_id: int, entry_id: int) -> Entry:
    row = db.execute("SELECT * FROM entries WHERE id=? AND list_id=?", (entry_id, list_id)).fetchone()
    if row is None:
        raise Gone(entry_id)
    return _entry(row)


# Disjoint sets in one trip. Include older try weeks so even late corrections count.
_WEEK = f"""
WITH named AS ({POT_QUERY}), attempts AS (SELECT * FROM habit_tries WHERE list_id=?),
parts AS (SELECT 1 AS part UNION ALL SELECT 0 UNION ALL SELECT 2)
SELECT p.*, e.id AS entry_id, e.item, e.amount_paise, e.category, e.day, e.by_user, e.version, e.chosen,
 t.id AS try_id, t.plan, t.request_id, t.started AS try_start, t.answer, t.put_batch, t.put_request, m.amount AS moved, n.enabled, n.last_day, q.dismissed, q.kept_id
FROM parts LEFT JOIN habit_nudges n ON n.list_id=? LEFT JOIN habit_prompts q ON q.list_id=?
LEFT JOIN named p ON parts.part=0
LEFT JOIN attempts t ON parts.part=2
LEFT JOIN pot_moves m ON t.put_batch=m.batch_id
LEFT JOIN entries e ON parts.part=1 AND e.list_id=? AND e.day<=? AND (e.day>=? OR EXISTS
 (SELECT 1 FROM attempts a WHERE e.day BETWEEN a.started AND a.finished AND COALESCE(a.answer,'')!='stopped'))
ORDER BY e.day DESC, e.id DESC, t.id DESC"""


def week_data(db, list_id, start, today):
    args = (*pot_args(list_id, today), list_id, list_id, list_id, list_id, today.isoformat(), start.isoformat())
    rows = db.execute(_WEEK, args).fetchall()
    pots = [read_pot(r) for r in rows if r["id"] is not None]
    entries = [Entry(r["entry_id"], list_id, r["item"], r["amount_paise"], r["category"],
                     date.fromisoformat(r["day"]), bool(r["by_user"]), r["version"], r["chosen"])
               for r in rows if r["entry_id"] is not None]
    tries = [dict(json.loads(r["plan"]), id=r["try_id"], start=date.fromisoformat(r["try_start"]),
                  request=r["request_id"], answer=r["answer"], batch=r["put_batch"],
                  put_request=r["put_request"], moved=r["moved"]) for r in rows if r["try_id"] is not None]
    prefs = dict(owner=list_id, enabled=rows[0]["enabled"] != 0, last=rows[0]["last_day"],
                 dismissed=rows[0]["dismissed"], kept_id=rows[0]["kept_id"])
    return pots, entries, tries, prefs


class Entries(Database):
    def week_data(self, list_id, start, today):
        with self._db() as db:
            return week_data(db, list_id, start, today)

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

    def month(self, list_id: int, days: tuple[date, date], before: tuple[date, date], limit: int) -> Month:
        """Entries and sums for the days, and a sum for each day of the range they are compared with."""
        start, end, before_start, before_end = (day.isoformat() for day in (*days, *before))
        with self._db() as db:
            rows = db.execute(_MONTH, (list_id, start, end, limit, list_id, before_start, before_end,
                                       list_id)).fetchall()
        parts: dict[str, list[dict]] = {}
        for row in rows:
            data = dict(row)
            parts.setdefault(data.pop("part"), []).append(data)
        entries = sorted(map(_entry, parts.get("entry", [])), key=lambda e: (e.day, e.id), reverse=True)
        by_day, before_by_day = ({r["day"]: r["amount_paise"] for r in parts.get(part, [])} for part in ("day", "before"))
        [oldest] = parts["earliest"]
        return Month(entries, by_day,
                     {r["category"]: r["amount_paise"] for r in parts.get("category", [])},
                     before_by_day, oldest["day"] and date.fromisoformat(oldest["day"]))

    def last_day(self, list_id: int, today: date) -> str | None:
        with self._db() as db:
            return db.execute("SELECT CAST(MAX(day) AS TEXT) AS day FROM entries WHERE list_id=? AND day<=?",
                              (list_id, today.isoformat())).fetchone()["day"]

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

    def entry(self, list_id: int, entry_id: int) -> Entry:
        with self._db() as db:
            return _find(db, list_id, entry_id)

    def apply(self, list_id: int, actions: list[Action], request_id: str,
              goal: GoalChange | PotChange | None = None) -> tuple[int, list[Change]]:
        with self._change(list_id) as db:
            return self._apply(db, list_id, actions, request_id, goal)

    def _apply(self, db, list_id: int, actions: list[Action], request_id: str,
               goal: GoalChange | PotChange | None = None, *, income=None, replacing_answer=False) -> tuple[int, list[Change]]:
        started = db.execute("INSERT INTO batches (list_id, request_id, changes, day) VALUES (?,?,'[]',?)"
                             " ON CONFLICT (list_id, request_id) DO NOTHING RETURNING id",
                             (list_id, request_id, today_india().isoformat())).fetchone()
        if started is None:
            return self._batch(db, list_id, request_id)
        batch_id = started[0]
        changes = [self._apply_one(db, list_id, a, batch_id) for a in actions]
        # After the entries: what was bought in the same breath is no longer in the money they have.
        apply_change = change_pot if isinstance(goal, PotChange) else change_goal
        notes = [apply_change(db, list_id, goal, batch_id)] if goal else []
        if income:
            notes.append(income.apply(db, list_id, batch_id))
        db.execute("UPDATE batches SET changes=? WHERE id=?", (_dump(changes, *notes), batch_id))
        self._entries_changed(db, list_id, replacing_answer=replacing_answer)
        return batch_id, changes

    @staticmethod
    def _apply_one(db, list_id: int, action: Action, batch_id: int) -> Change:
        if action.type == "add":
            row = db.execute(
                "INSERT INTO entries (list_id, item, amount_paise, category, day, by_user, version, chosen)"
                " VALUES (?,?,?,?,?,?,1,?) RETURNING *",
                (list_id, action.item, action.amount_paise, action.category,
                 action.day.isoformat(), int(action.by_user), batch_id if action.by_user else 0)).fetchone()
            return Change(None, _entry(row))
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
        return saved_batch(row, request_id) if row else None

    def batch(self, list_id: int, request_id: str) -> tuple[int, list[Change]] | None:
        with self._db() as db:
            return self._batch(db, list_id, request_id)

    def undo(self, list_id: int, batch_id: int) -> None:
        with self._change(list_id) as db:
            row = db.execute("SELECT changes, undone FROM batches WHERE id=? AND list_id=?",
                             (batch_id, list_id)).fetchone()
            if row is None:
                raise Gone(batch_id)
            if row["undone"]:
                return
            for change in _net(_load(row["changes"])):
                self._undo_one(db, list_id, change)
            if not undo_money(db, list_id, batch_id, income_note(row["changes"])):
                raise UndoConflict
            if not all(undo_goal(db, list_id, note) for note in _goal_notes(row["changes"])):
                raise UndoConflict
            for item in json.loads(row["changes"]):
                if "pot" in item and not undo_pot(db, list_id, item["pot"]):
                    raise UndoConflict
            if row["changes"] != "[]":
                self._entries_changed(db, list_id)
            db.execute("UPDATE chat_turns SET undone=1 WHERE list_id=? AND batch_id=?", (list_id, batch_id))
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
            # Undoing a card statement can restore the original payment at a newer version.
            if replace(current, version=change.after.version) != change.after or not db.execute(
                    "SELECT 1 FROM card_entries WHERE list_id=? AND entry_id=?", (list_id, current.id)).fetchone():
                raise UndoConflict
        if change.before is None:
            db.execute("DELETE FROM entries WHERE id=?", (current.id,))
        else:
            _put(db, replace(change.before, version=current.version + 1))
