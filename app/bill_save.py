"""Only the reviewer's confirmed share goes into the ledger."""
from dataclasses import replace
from decimal import Decimal
from typing import Annotated, Literal

from pydantic import BaseModel, Field, StrictBool

from app.bills import suggestion
from app.errors import ApiError
from app.routes import Name, RequestId, _with_note
from app.rules import CATEGORIES, MAX_RUPEES, InvalidAction, validate
from app.usage import _count
from app.views import changes_view

Paise = Annotated[int, Field(strict=True, ge=1, le=MAX_RUPEES * 100)]


class Purchase(BaseModel):
    request_id: RequestId
    shop: Name
    date: Annotated[str, Field(pattern=r"^\d{4}-\d{2}-\d{2}$")]
    total: Paise
    items: list[Paise | None] = Field(default_factory=list, max_length=50)
    extras: int = Field(default=0, strict=True, ge=-2 * MAX_RUPEES * 100, le=54 * MAX_RUPEES * 100)
    incomplete: StrictBool = False
    suggested: str | None = None
    category: str | None = None
    mode: Literal["all", "equal", "mine"] = "all"
    share: Paise | None = None
    people: Annotated[int, Field(strict=True, ge=2, le=999)] | None = None
    confirmed: StrictBool = False

    def mismatch(self):
        if self.incomplete or not self.items or None in self.items:
            return False
        difference = self.total - sum(self.items)
        return abs(difference) > 100 and abs(difference - self.extras) > 100

    def portion(self):
        if self.mode == "all":
            return self.total
        if self.mode == "mine" and self.share and self.share <= self.total:
            return self.share
        if self.mode == "equal" and self.people and self.people <= self.total:
            # Nearest paisa. Round a half paisa up.
            return (self.total + self.people // 2) // self.people
        raise InvalidAction("share")


def _duplicate(db, list_id, action, total):
    rows = db.execute("SELECT e.item FROM entries e LEFT JOIN bill_totals b ON e.id=b.entry_id"
                      " WHERE e.list_id=? AND e.day=? AND COALESCE(b.total,e.amount_paise)=?",
                      (list_id, action.day.isoformat(), total)).fetchall()
    return any(row[0].casefold() == action.item.casefold() for row in rows)


def _save(caller, bill, action):
    store, owner = caller.store, caller.list_id
    with store._change(owner) as db:
        prior = store._batch(db, owner, bill.request_id)
        if prior:
            return changes_view(*prior)
        if not bill.confirmed:
            mismatch = bill.mismatch()
            duplicate = _duplicate(db, owner, action, bill.total)
            if duplicate or mismatch:
                return dict(duplicate=duplicate, mismatch=mismatch)
        # Keep the regular manual quota in this transaction so simultaneous taps only count once.
        [used] = _count(db, caller.today, ("by_hand", str(owner)))
        if used > caller.settings.by_hand_per_day:
            raise ApiError("limit")
        done = store._apply(db, owner, [action], bill.request_id)
        if action.amount_paise != bill.total:
            # Look up the original total even after undoing a deletion. Entry ids are never reused.
            entry = done[1][0].after
            db.execute("INSERT INTO bill_totals (entry_id,list_id,total) VALUES (?,?,?)",
                       (entry.id, owner, bill.total))
        return changes_view(*done)


def save_bill(caller, bill):
    [action] = validate([dict(type="add", item=bill.shop, date=bill.date,
                              amount=Decimal(bill.portion()) / 100)], set(), [], caller.today)
    chosen = bill.category in CATEGORIES or (
        bill.category is not None and bill.category in caller.store.customs(caller.list_id))
    if chosen:
        category = bill.category
    else:
        learned = caller.store.learned(caller.list_id)
        category = learned.get(action.item.casefold(), suggestion(bill.suggested))
    result = _save(caller, bill, replace(action, category=category, by_user=chosen))
    return _with_note(caller, result) if "changes" in result else result
