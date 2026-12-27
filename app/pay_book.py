"""What the phone needs to read a payment message by itself, and the ways to save besides one expense.

No message, payee or guess ever comes here. The book goes to the phone, and only a tap brings something back.
"""
from datetime import timedelta
from typing import Annotated

from fastapi import APIRouter
from pydantic import BaseModel, Field

from app.bill_save import Paise
from app.caller import Visitor
from app.entries import _find
from app.errors import ApiError
from app.habit_nudges import with_nudge
from app.money_cards import cards
from app.money_save import Row, Selection, save_batch
from app.routes import RequestId, _with_note
from app.rules import OTHER, Action, InvalidAction
from app.shop_words import RULES, category
from app.usage import _count
from app.views import changes_view, ok

router = APIRouter(prefix="/api/pay")
REFUND_DAYS = 60
INCOME_DAYS = 100
MANY = 1000
Source = Annotated[str, Field(pattern=r"^pay:[a-f0-9]{60}$")]


class PaidRow(Row):
    source: Source


class Several(BaseModel):
    request_id: RequestId
    rows: list[PaidRow] = Field(min_length=1, max_length=40)


class Refund(BaseModel):
    request_id: RequestId
    source: Source
    entry: int = Field(strict=True, ge=1, lt=2 ** 63)
    amount: Paise


def _read(db, owner, today):
    paid = {row["entry_id"]: row["source"] for row in db.execute(
        "SELECT entry_id,source FROM statement_sources WHERE list_id=? AND source LIKE ?"
        " ORDER BY entry_id DESC LIMIT ?", (owner, "pay:%", MANY)).fetchall()}
    entries = [dict(row) for row in db.execute(
        "SELECT id,item,amount_paise AS amount,category,day AS date FROM entries WHERE list_id=? AND day>=?"
        " ORDER BY day DESC,id DESC LIMIT ?", (owner, str(today - timedelta(REFUND_DAYS)), MANY)).fetchall()]
    income = [dict(row) for row in db.execute(
        "SELECT item,amount_paise AS amount,kind,day AS date,source FROM income WHERE list_id=? AND day>=?"
        " ORDER BY day DESC,id DESC LIMIT ?", (owner, str(today - timedelta(INCOME_DAYS)), MANY)).fetchall()]
    refunds = db.execute("SELECT source,item,amount,day FROM pay_returns WHERE list_id=? ORDER BY batch DESC LIMIT ?",
                         (owner, MANY)).fetchall()
    alive = {row[0] for row in db.execute(
        "SELECT e.id FROM entries e JOIN statement_sources s ON s.entry_id=e.id AND s.list_id=e.list_id"
        " WHERE e.list_id=? AND s.source LIKE ?", (owner, "pay:%")).fetchall()}
    return dict(entries=[{**e, "source": paid.get(e["id"])} for e in entries], income=income,
                refunds=[row[0] for row in refunds], back=[dict(item=r[1], amount=r[2], date=r[3]) for r in refunds],
                saved=[source for number, source in paid.items() if number in alive],
                gone=[source for number, source in paid.items() if number not in alive],
                cards=[{key: card[key] for key in ("card", "in_book", "category")}
                       for card in cards(db, owner, today).values()])


@router.get("/book")
def book(caller: Visitor):
    """The last weeks, so that the phone can find a refund, a known payer and what is there already."""
    with caller.store._db() as db:
        found = _read(db, caller.list_id, caller.today)
    return ok({**found, "learned": caller.store.learned(caller.list_id), "shops": RULES})


@router.post("/several")
def several(caller: Visitor, body: Several):
    """The ticked rows of one sheet, with one Undo. What may be there already is named and not saved."""
    learned = caller.store.learned(caller.list_id)
    for row in body.rows:
        if row.flow not in ("expense", "income"):
            raise InvalidAction("flow")
        row.chosen = row.chosen and row.category is not None
        if row.flow == "expense" and row.category is None:
            row.category = category(row.item, learned) or OTHER
    view, changes = save_batch(caller, Selection(request_id=body.request_id, rows=body.rows), manual=True)
    return ok(_with_note(caller, view) if changes else view)


@router.post("/refund")
def refund(caller: Visitor, body: Refund):
    """Takes what came back off one expense. The same message can do so only once, unless it was undone."""
    owner, store = caller.list_id, caller.store
    with store._change(owner) as db:
        done = store._batch(db, owner, body.request_id)
        if done is None and db.execute("SELECT 1 FROM pay_returns WHERE list_id=? AND source=?",
                                       (owner, body.source)).fetchone():
            done = None, []
        if done is None:
            entry = _find(db, owner, body.entry)
            left = entry.amount_paise - body.amount
            if left < 0:
                raise InvalidAction("amount")
            [used] = _count(db, caller.today, ("edit", str(owner)))
            if used > caller.settings.edits_per_day:
                raise ApiError("limit")
            action = Action("change" if left else "delete", body.entry, None, left or None, None, None)
            done = store._apply(db, owner, [action], body.request_id)
            # What it cost before, so that a bank statement or a second message does not bring it back.
            db.execute("INSERT INTO pay_returns(list_id,source,batch,item,amount,day) VALUES (?,?,?,?,?,?)",
                       (owner, body.source, done[0], entry.item, entry.amount_paise, entry.day.isoformat()))
    return ok(with_nudge(caller, changes_view(*done)))
