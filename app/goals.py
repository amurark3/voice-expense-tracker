"""The monthly limit that the app had once. Nobody sees it or is counted against it any more: its rows only stay so that an
old change can still be undone, and so that they go along when two lists become one."""

_COLUMNS = ("first_day", "last_day", "money", "saving", "after_entry", "batch")
# As the notes in the batches name them.
_NAMES = ("first", "last", "money", "saving", "after_entry", "batch")


def _read(db, list_id: int) -> dict | None:
    row = db.execute(f"SELECT {', '.join(_COLUMNS)} FROM goals WHERE list_id=?", (list_id,)).fetchone()
    return {name: row[column] for name, column in zip(_NAMES, _COLUMNS)} if row else None


def _write(db, list_id: int, goal: dict | None) -> None:
    db.execute("DELETE FROM goals WHERE list_id=?", (list_id,))
    if goal:
        db.execute(f"INSERT INTO goals (list_id, {', '.join(_COLUMNS)}) VALUES (?,?,?,?,?,?,?)",
                   (list_id, *(goal[name] for name in _NAMES)))


def undo_goal(db, list_id: int, note: dict) -> bool:
    """Puts the row back as it was. False when it was changed again since."""
    if _read(db, list_id) != note["after"]:
        return False
    _write(db, list_id, note["before"])
    return True


def move_goal(db, source: int, target: int) -> bool:
    """Takes the row along to another list, unless that has one set later."""
    ours, theirs = _read(db, source), _read(db, target)
    if ours is None or theirs and theirs["batch"] > ours["batch"]:
        return False
    _write(db, target, ours)
    return True
