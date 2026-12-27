"""What the app left behind for someone who had set a monthly limit, before the limit went away."""
import json
from datetime import timedelta


def set_limit(store, mine, day, saving=3000, money=6000, request="goal", with_batch=True):
    """The row, and the batch that made it. Returns the number of the batch."""
    with store._change(mine) as db:
        before = store_row(db, mine)
        batch = db.execute("INSERT INTO batches (list_id, request_id, changes, day) VALUES (?,?,'[]',?) RETURNING id",
                           (mine, request, day.isoformat())).fetchone()[0]
        after = dict(first=day.isoformat(), last=(day+timedelta(5)).isoformat(), money=money*100, saving=saving*100,
                     after_entry=0, batch=batch)
        note = {"before": None, "after": None, "goal": {"before": before, "after": after}}
        db.execute("UPDATE batches SET changes=? WHERE id=?", (json.dumps([note]), batch))
        db.execute("DELETE FROM goals WHERE list_id=?", (mine,))
        db.execute("INSERT INTO goals (list_id, first_day, last_day, money, saving, after_entry, batch) VALUES (?,?,?,?,?,?,?)",
                   (mine, *after.values()))
    return batch


def store_row(db, mine):
    row = db.execute("SELECT first_day, last_day, money, saving, after_entry, batch FROM goals WHERE list_id=?", (mine,)).fetchone()
    return row and dict(first=row["first_day"], last=row["last_day"], money=row["money"], saving=row["saving"],
                        after_entry=row["after_entry"], batch=row["batch"])


def limit_of(store, mine):
    with store._db() as db:
        return store_row(db, mine)
