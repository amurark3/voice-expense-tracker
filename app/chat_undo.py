"""Takes back a week's try, its last change of number or its end, from the turn that made it."""
import json

from app.database import Gone
from app.entries import UndoConflict

_LATEST = "SELECT id, plan, answer, put_batch FROM habit_tries WHERE list_id=? ORDER BY id DESC LIMIT 1"


def newest(db, owner):
    row = db.execute(_LATEST, (owner,)).fetchone()
    return row and dict(row, plan=json.loads(row["plan"])) if row else None


def _still(data, attempt):
    """Whether the try is as this turn left it."""
    shown = data.get("try") or {}
    answer = "stopped" if data["try_was"].get("ended") else None
    return bool(attempt and attempt["id"] == shown.get("id") and attempt["answer"] == answer and not attempt["put_batch"]
                and attempt["plan"]["limit"] == shown.get("limit"))


def undoable(turn, undone, attempt):
    return "try_was" in turn and not undone and _still(turn, attempt)


def undo_try(caller, number):
    store, owner = caller.store, caller.list_id
    with store._change(owner) as db:
        row = db.execute("SELECT data, undone FROM chat_turns WHERE list_id=? AND id=?",
                         (owner, number)).fetchone()
        data = json.loads(row["data"]) if row else {}
        if "try_was" not in data:
            raise Gone(number)
        if row["undone"]:
            return
        attempt = newest(db, owner)
        if not _still(data, attempt):
            raise UndoConflict
        before = data["try_was"]["limit"]
        if data["try_was"].get("ended"):
            db.execute("UPDATE habit_tries SET answer=NULL WHERE list_id=? AND id=?", (owner, attempt["id"]))
        elif before is None:
            db.execute("DELETE FROM habit_tries WHERE list_id=? AND id=?", (owner, attempt["id"]))
        else:
            plan = {**attempt["plan"], "limit": before}
            db.execute("UPDATE habit_tries SET plan=? WHERE list_id=? AND id=?", (json.dumps(plan), owner, attempt["id"]))
        db.execute("UPDATE chat_turns SET undone=1 WHERE list_id=? AND id=?", (owner, number))
        # What was said about it is no longer true, so it is not spoken again.
        db.execute("UPDATE talks SET answer=NULL WHERE list_id=?", (owner,))
