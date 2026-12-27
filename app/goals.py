"""The savings goal of each list. Changes to it are kept in batches, so that they can be undone like any other."""
from dataclasses import asdict, dataclass, replace
from datetime import date

from app.database import Database, Gone
from app.gullak import Days, Goal, new_goal, with_saving

_COLUMNS = "first_day, last_day, money, saving, after_entry, batch"
# One statement, so that the goal and what was spent belong to the same moment.
_WITH_DAYS = f"""
SELECT {_COLUMNS}, (SELECT CAST(SUM(m.amount) AS BIGINT) FROM pot_moves m JOIN pots p ON p.id=m.pot_id
  WHERE p.list_id=g.list_id AND m.day <= g.last_day AND (m.day > g.first_day
  OR m.day = g.first_day AND m.batch_id > g.batch)) AS reserved, e.day AS day, CAST(e.spent AS BIGINT) AS spent FROM goals g
LEFT JOIN (SELECT g2.list_id, x.day, SUM(x.amount_paise) AS spent FROM goals g2 JOIN entries x ON x.list_id=g2.list_id
  AND x.day BETWEEN g2.first_day AND g2.last_day AND x.id>g2.after_entry WHERE g2.list_id=?
  GROUP BY g2.list_id, x.day) e ON e.list_id=g.list_id
WHERE g.list_id=?"""


@dataclass(frozen=True)
class GoalChange:
    """What to make of the goal. Without money only the amount to save changes. Without either it is removed."""
    today: date
    saving: int | None = None
    money: int | None = None


def _goal(row) -> Goal:
    return Goal(date.fromisoformat(row["first_day"]), date.fromisoformat(row["last_day"]), row["money"], row["saving"],
                row["after_entry"], row["batch"])


def _read(db, list_id: int) -> Goal | None:
    row = db.execute(f"SELECT {_COLUMNS} FROM goals WHERE list_id=?", (list_id,)).fetchone()
    return _goal(row) if row else None


def _write(db, list_id: int, goal: Goal | None) -> None:
    db.execute("DELETE FROM goals WHERE list_id=?", (list_id,))
    if goal:
        db.execute(f"INSERT INTO goals (list_id, {_COLUMNS}) VALUES (?,?,?,?,?,?,?)",
                   (list_id, goal.first.isoformat(), goal.last.isoformat(), goal.money, goal.saving, goal.after_entry,
                    goal.batch))


def _next_number(db, list_id: int) -> int:
    """Takes the number the next entry would get. Every earlier entry has a lower one, also one that is deleted now and
    comes back, and so do those of a list that joins at a sign-in."""
    number = db.execute("INSERT INTO entries (list_id, item, amount_paise, category, day, by_user, version)"
                        " VALUES (?,'',0,'',?,0,0) RETURNING id", (list_id, date.min.isoformat())).fetchone()[0]
    db.execute("DELETE FROM entries WHERE id=?", (number,))
    return number


def _changed(db, list_id: int, old: Goal | None, change: GoalChange, batch_id: int) -> Goal | None:
    if change.saving is None:
        return None
    if change.money is not None:
        return replace(new_goal(change.money, change.saving, change.today), after_entry=_next_number(db, list_id),
                       batch=batch_id)
    if old is None or change.today > old.last:
        raise Gone("goal")
    return replace(with_saving(old, change.saving), batch=batch_id)


def _dump(goal: Goal | None) -> dict | None:
    if goal is None:
        return None
    # Deposits are read from pot_moves at display time. Keep existing monthly batch notes portable.
    data = asdict(goal)
    del data["reserved"]
    return {**data, "first": goal.first.isoformat(), "last": goal.last.isoformat()}


def _load(data: dict | None) -> Goal | None:
    return data and Goal(**{**data, "first": date.fromisoformat(data["first"]), "last": date.fromisoformat(data["last"])})


def change_goal(db, list_id: int, change: GoalChange, batch_id: int) -> dict:
    """Makes the change and returns the note of it for the batch."""
    old = _read(db, list_id)
    new = _changed(db, list_id, old, change, batch_id)
    _write(db, list_id, new)
    # Without an entry before or after, versions of the app that know no goals pass over it.
    return {"before": None, "after": None, "goal": {"before": _dump(old), "after": _dump(new)}}


def undo_goal(db, list_id: int, note: dict) -> bool:
    """Puts the goal back as it was. False when it was changed again since."""
    if _read(db, list_id) != _load(note["after"]):
        return False
    _write(db, list_id, _load(note["before"]))
    return True


def move_goal(db, source: int, target: int) -> bool:
    """Takes the goal along to another list, unless that has one set later."""
    ours, theirs = _read(db, source), _read(db, target)
    if ours is None or theirs and theirs.batch > ours.batch:
        return False
    _write(db, target, ours)
    return True


class Goals(Database):
    def goal(self, list_id: int) -> tuple[Goal, Days] | None:
        """The goal, also one that has ended, with what was spent on each of its days."""
        with self._db() as db:
            rows = db.execute(_WITH_DAYS, (list_id, list_id)).fetchall()
        if not rows:
            return None
        return replace(_goal(rows[0]), reserved=rows[0]["reserved"] or 0), {date.fromisoformat(row["day"]): row["spent"] for row in rows if row["day"]}
