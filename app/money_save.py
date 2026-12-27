"""One list lock, request id and ordinary Undo for both sides of an import."""
from datetime import date
from typing import Annotated, Literal

from fastapi import APIRouter
from pydantic import BaseModel, Field, StrictBool

from app.bill_save import Paise
from app.caller import Visitor
from app.entries import _dump
from app.errors import ApiError
from app.money_cards import add_bill, card_name, cards, choose, projection, reconcile
from app.routes import Name, RequestId
from app.rules import Action, CATEGORIES, InvalidAction, today_india
from app.statement_rows import LIMIT
from app.usage import _count
from app.views import changes_view, ok

router = APIRouter()
Day = Annotated[str, Field(pattern=r"^[0-9]{4}-[0-9]{2}-[0-9]{2}$")]
Kind = Literal["salary", "business", "interest", "gift", "other"]


class Details(BaseModel):
    card: Name | None = None
    in_book: StrictBool | None = None
    category: Name | None = None
    kind: Kind | None = None
    confirmed: StrictBool = False


class Row(Details):
    flow: Literal["expense", "purchase", "income", "payment"] = "expense"
    item: Name
    amount: Paise
    date: Day
    source: Annotated[str, Field(pattern=r"^(([a-z]+:)?[a-f0-9]{64}|pay:[a-f0-9]{60})$")] | None = None
    chosen: StrictBool = False


class Bill(BaseModel):
    card: Name
    date: Day
    due: Day | None = None
    amount: Paise


class Selection(BaseModel):
    request_id: RequestId
    rows: list[Row] = Field(max_length=LIMIT)
    bill: Bill | None = None


class Manual(Details):
    request_id: RequestId
    flow: Literal["income", "payment", "bill", "choice"]
    amount: Paise | None = None
    date: Day | None = None
    due: Day | None = None
    item: Name | None = None
    source: Annotated[str, Field(pattern=r"^pay:[a-f0-9]{60}$")] | None = None


def _day(value, latest):
    try:
        day = date.fromisoformat(value)
    except (ValueError, TypeError):
        raise InvalidAction("date") from None
    if day > latest:
        raise InvalidAction("future")
    return day


def validate(body, today, allowed, manual):
    if not body.rows and not body.bill and not manual:
        raise InvalidAction("empty")
    if body.bill:
        issued = _day(body.bill.date, today)
        if body.bill.due and _day(body.bill.due, date.max) < issued:
            raise InvalidAction("due")
    for row in body.rows:
        _day(row.date, today)
        prefix = "" if row.flow == "expense" else row.flow + ":"
        if not manual and (not row.source or row.source.startswith("pay:") or row.source[:-64] != prefix):
            raise InvalidAction("source")
        if not row.item.strip() or (row.flow == "income" and not row.kind):
            raise InvalidAction("item")
        if row.flow in ("purchase", "expense") and row.category not in allowed:
            raise InvalidAction("category")
        if row.flow == "purchase" and (not body.bill or row.date > body.bill.date):
            raise InvalidAction("bill")


def _rows(db, owner, rows, matches):
    picked, duplicates, seen = [], [], set()
    for i, (row, status) in enumerate(zip(rows, matches(db, owner, [r.model_dump() for r in rows]))):
        if status == "saved" or row.source in seen:
            continue
        if status == "duplicate" and not row.confirmed:
            duplicates.append(i)
        picked.append(row)
        seen.add(row.source)
    return picked, duplicates


def _insert(db, owner, batch, rows, changes):
    expenses = iter(changes)
    sources, receipts = [], []
    for row in rows:
        if row.flow == "income":
            saved = db.execute("INSERT INTO income(list_id,batch,item,amount_paise,day,kind,source)"
                               " VALUES (?,?,?,?,?,?,?) RETURNING *",
                               (owner, batch, row.item.strip(), row.amount, row.date, row.kind, row.source))
            receipts.append(dict(saved.fetchone()))
        elif row.flow == "payment":
            db.execute("INSERT INTO card_payments(list_id,batch,card,amount,day,source) VALUES (?,?,?,?,?,?)",
                       (owner, batch, row.card, row.amount, row.date, row.source))
        else:
            sources.append((next(expenses).after.id, owner, row.source))
    if sources:
        db.execute("INSERT INTO statement_sources(entry_id,list_id,source) VALUES "
                   + ",".join("(?,?,?)" for _ in sources), [v for triple in sources for v in triple])
    return receipts


def _card_state(db, caller, body, rows, choice, allowed):
    current = cards(db, caller.list_id, caller.today)
    touched = {}
    known = {name.casefold(): name for name in current}

    def get(record):
        name = card_name(record.card)
        record.card = known.setdefault(name.casefold(), name)
        empty = dict(card=record.card, bills=[], unmatched=[], category=None, in_book=None)
        if record.card not in touched:
            old = current.get(record.card, empty)
            touched[record.card] = dict(old, before=projection(old))
        return touched[record.card]

    if body.bill:
        card = get(body.bill)
        if any(r.flow == "purchase" for r in rows) and card["in_book"] is None:
            card["in_book"] = True
    for row in [r for r in rows if r.flow == "payment"] + ([choice] if choice else []):
        card = get(row)
        if row is not choice and card["in_book"] is not None:
            if row.in_book not in (None, card["in_book"]) or row.in_book is False and row.category != card["category"]:
                raise InvalidAction("stale choice")
            continue
        choose(card, row.in_book, row.category, allowed)
    return touched


def _apply(db, caller, body, rows, touched):
    owner, store = caller.list_id, caller.store
    [used] = _count(db, caller.today, ("by_hand", str(owner)))
    if used > caller.settings.by_hand_per_day:
        raise ApiError("limit")
    actions = [Action("add", None, r.item.strip(), r.amount, r.category, date.fromisoformat(r.date), r.chosen)
               for r in rows if r.flow in ("expense", "purchase")]
    if actions:
        batch, changes = store._apply(db, owner, actions, body.request_id)
    else:
        # Income alone must not invalidate an answer about expenses.
        batch = db.execute("INSERT INTO batches(list_id,request_id,changes,day) VALUES (?,?,'[]',?) RETURNING id",
                           (owner, body.request_id, today_india().isoformat())).fetchone()[0]
        changes = []
    if _insert(db, owner, batch, rows, changes):
        db.execute("UPDATE talks SET answer=NULL WHERE list_id=? AND data LIKE ?", (owner, '%"income_answer": true%'))
    if body.bill:
        add_bill(db, owner, batch, touched[body.bill.card], body.bill, any(r.flow == "purchase" for r in rows))
    for name, card in touched.items():
        answer = card["in_book"]
        db.execute("INSERT INTO card_choices(list_id,card,batch,in_book,category) VALUES (?,?,?,?,?)",
                   (owner, name, batch, None if answer is None else int(answer), card["category"]))
    if touched:
        changes.extend(reconcile(db, caller, batch, touched))
        if changes and not actions:
            store._entries_changed(db, owner)
        db.execute("UPDATE batches SET changes=? WHERE list_id=? AND id=?", (_dump(changes), owner, batch))
    return changes_view(batch, changes), changes


def save_batch(caller, body, *, manual=False, choice=None):
    from app.statement_review import matches
    owner, store = caller.list_id, caller.store
    allowed = set(CATEGORIES).union(store.customs(owner))
    validate(body, caller.today, allowed, manual)
    with store._change(owner) as db:
        prior = store._batch(db, owner, body.request_id)
        if prior:
            return changes_view(*prior), prior[1]
        rows, duplicates = _rows(db, owner, body.rows, matches) if body.rows else ([], [])
        if duplicates:
            return dict(duplicates=duplicates), []
        touched = _card_state(db, caller, body, rows, choice, allowed)
        if not rows and not choice:
            if not body.bill or any(b["date"] == body.bill.date and b["amount"] == body.bill.amount
                                    and (not body.bill.due or b["due"] == body.bill.due)
                                    for b in touched[body.bill.card]["bills"]):
                return changes_view(None, []), []
        return _apply(db, caller, body, rows, touched)


@router.post("/api/money")
def record(caller: Visitor, body: Manual):
    data = body.model_dump()
    selection = Selection(request_id=body.request_id, rows=[])
    choice = None
    if body.flow == "choice":
        if body.in_book is None:
            raise InvalidAction("answer")
        choice = body
    else:
        if not body.amount or not body.date:
            raise InvalidAction("amount")
        if body.flow == "bill":
            card_name(body.card)
            selection.bill = Bill(**data)
        else:
            if body.flow == "payment":
                data["item"] = card_name(body.card)
            elif not body.item:
                raise InvalidAction("item")
            selection.rows.append(Row(**data))
    return ok(save_batch(caller, selection, manual=True, choice=choice)[0])
