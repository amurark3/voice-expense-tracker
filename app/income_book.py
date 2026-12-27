"""Resolve receipts under the book lock. Keep prior versions only in the existing Undo log."""
import json
from dataclasses import dataclass

from app.wording import plain


@dataclass
class Receipt:
    before: dict | None
    row: object | None

    def apply(self, db, owner, batch):
        from app.money_save import _insert
        after = None
        if not self.before:
            [after] = _insert(db, owner, batch, [self.row], [])
        elif self.row:
            after = dict(db.execute("UPDATE income SET amount_paise=?,batch=? WHERE list_id=? AND id=? RETURNING *",
                                    (self.row.amount, batch, owner, self.before["id"])).fetchone())
        else:
            db.execute("DELETE FROM income WHERE list_id=? AND id=?", (owner, self.before["id"]))
        return {"income": {"before": self.before, "after": after}}


def _target(db, owner, request):
    query = "SELECT * FROM income WHERE list_id=? AND kind=?"
    args = [owner, request["kind"]]
    for key, field in (("date", "day"), ("old", "amount_paise")):
        if request.get(key):
            query += f" AND {field}=?"
            args.append(request[key])
    found = db.execute(query + " LIMIT 2", args).fetchall()
    if len(found) != 1 or request.get("item") and plain(request["item"]) != plain(found[0]["item"]):
        return None
    return dict(found[0])


def prepare(db, owner, today, request):
    """Use exactly the manual row validation and duplicate check, including for a replacement amount."""
    from app.money_save import Row, Selection, _rows, validate
    from app.statement_review import matches
    before = None
    if request["op"] != "add":
        before = _target(db, owner, request)
        if not before:
            return None, "which"
        if request["op"] == "delete":
            return Receipt(before, None), None
    row = Row(flow="income", kind=request["kind"], amount=request["amount"],
              date=before["day"] if before else request["date"],
              item=before["item"] if before else request["item"], confirmed=request.get("confirmed", False))
    selection = Selection(request_id="income", rows=[row])
    validate(selection, today, set(), True)
    picked, duplicates = _rows(db, owner, selection.rows, matches)
    if not picked or duplicates:
        return None, "duplicate"
    return Receipt(before, row), None


def note(changes):
    return next((item["income"] for item in json.loads(changes) if "income" in item), None)


def superseded(db, owner):
    # Even a manual or statement batch can have a receipt corrected or removed later.
    rows = db.execute("SELECT changes FROM batches WHERE list_id=? AND undone=0 AND changes LIKE ?",
                      (owner, '%"income":%')).fetchall()
    return {item["before"]["batch"] for row in rows if (item := note(row[0])) and item["before"]}


def restore(db, owner, change):
    old = change and change["before"]
    if not old:
        return True
    # A statement may have been reimported while its receipt was missing.
    row = db.execute("INSERT INTO income(id,list_id,batch,item,amount_paise,day,kind,source)"
                     " VALUES (?,?,?,?,?,?,?,?) ON CONFLICT DO NOTHING RETURNING id",
                     (old["id"], owner, old["batch"], old["item"], old["amount_paise"], old["day"],
                      old["kind"], old["source"])).fetchone()
    return bool(row)


def card(change):
    """Don't expose the source fingerprint or internal batch ids in chat."""
    def side(row):
        return row and dict(item=row["item"], date=row["day"], amount=row["amount_paise"] / 100, kind=row["kind"])

    return {key: side(value) for key, value in change.items()}


class SharedName(Exception):
    """A proposed spoken expense edit could instead refer to a receipt."""


def check_names(db, owner, actions):
    targets = [action.entry_id for action in actions if action.type != "add"]
    if not targets:
        return
    marks = ",".join("?" * len(targets))
    if db.execute("SELECT 1 FROM entries e JOIN income i ON i.list_id=e.list_id"
                  " AND LOWER(TRIM(i.item))=LOWER(TRIM(e.item))"
                  f" WHERE e.list_id=? AND e.id IN ({marks}) LIMIT 1", (owner, *targets)).fetchone():
        raise SharedName
