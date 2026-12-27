"""Only the selection crosses this boundary. No statement or pending draft is persisted."""
from collections import defaultdict
from dataclasses import replace
from decimal import Decimal
from typing import Annotated

from pydantic import BaseModel, Field, StrictBool

from app.bill_save import Paise
from app.errors import ApiError
from app.routes import Name, RequestId, _with_note
from app.rules import CATEGORIES, InvalidAction, validate
from app.statement_review import matches
from app.statement_rows import LIMIT
from app.summary import CAN_CUT
from app.usage import _count
from app.views import changes_view


class Expense(BaseModel):
    item: Name
    amount: Paise
    date: Annotated[str, Field(pattern=r"^[0-9]{4}-[0-9]{2}-[0-9]{2}$")]
    category: Name
    source: Annotated[str, Field(pattern=r"^[a-f0-9]{64}$")]
    chosen: StrictBool = False
    confirmed: StrictBool = False


class Selection(BaseModel):
    request_id: RequestId
    rows: list[Expense] = Field(min_length=1, max_length=LIMIT)


def _tip(entries):
    flexible = [entry for entry in entries if entry.category in CAN_CUT]
    if not flexible:
        return dict(plan=True, amount=sum(e.amount_paise for e in entries))
    groups = defaultdict(list)
    for entry in flexible:
        if entry.amount_paise <= 20000:
            groups[entry.item.casefold()].append(entry)
    if not groups:
        biggest = max(flexible, key=lambda e: e.amount_paise)
        return dict(item=biggest.item, count=1, amount=biggest.amount_paise)
    amounts = lambda group: sum(e.amount_paise for e in group)
    group = max(groups.values(), key=lambda g: (len(g), amounts(g)))
    return dict(item=group[0].item, count=len(group), amount=amounts(group))


def _actions(caller, rows):
    customs = caller.store.customs(caller.list_id)
    if any(r.category not in CATEGORIES and r.category not in customs for r in rows):
        raise InvalidAction("category")
    raw = [dict(type="add", item=r.item, date=r.date, amount=Decimal(r.amount)/100) for r in rows]
    actions = validate(raw, set(), customs, caller.today)
    return [replace(a, category=r.category, by_user=r.chosen) for a, r in zip(actions, rows)]


def _save(caller, body, actions):
    owner, store = caller.list_id, caller.store
    with store._change(owner) as db:
        prior = store._batch(db, owner, body.request_id)
        if prior:
            return changes_view(*prior), prior[1]
        states = matches(db, owner, [r.model_dump() for r in body.rows])
        picked, duplicates = {}, []
        for i, (row, state) in enumerate(zip(body.rows, states)):
            if state == "saved":
                continue
            if state == "duplicate" and not row.confirmed:
                duplicates.append(i)
            picked.setdefault(row.source, actions[i])
        if duplicates:
            return dict(duplicates=duplicates), []
        if not picked:
            return changes_view(None, []), []
        [used] = _count(db, caller.today, ("by_hand", str(owner)))
        if used > caller.settings.by_hand_per_day:
            raise ApiError("limit")
        batch, changes = store._apply(db, owner, list(picked.values()), body.request_id)
        values = [(change.after.id, owner, source) for change, source in zip(changes, picked)]
        db.execute("INSERT INTO statement_sources (entry_id,list_id,source) VALUES "
                   + ",".join("(?,?,?)" for _ in values), [v for triple in values for v in triple])
        return changes_view(batch, changes), changes


def save(caller, body):
    view, changes = _save(caller, body, _actions(caller, body.rows))
    if changes and all(c.after for c in changes):
        view["tip"] = _tip([c.after for c in changes])
        return _with_note(caller, view)
    return view
