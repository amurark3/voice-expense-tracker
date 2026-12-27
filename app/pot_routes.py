"""Guest-only forms for the named goals."""
from typing import Annotated, Literal

from fastapi import APIRouter, Query
from pydantic import BaseModel, StrictBool

from app.caller import Visitor
from app.goal_page import goal_view
from app.limits import count_by_hand
from app.pot_page import page, view
from app.pots import PotChange, checked
from app.routes import Amount, Id, Name, RequestId
from app.rules import InvalidAction
from app.views import changes_view, ok

router = APIRouter(prefix="/api/goals")


class Request(BaseModel, extra="forbid"):
    request_id: RequestId


class Edit(Request):
    name: Name | None = None
    target: Amount | None = None
    by: str | None = None
    monthly: Amount | None = None
    icon: str | None = None
    fixed: StrictBool | None = None


class New(Edit):
    name: Name
    target: Amount
    saved: Amount = 0


class Move(Request):
    amount: Amount
    kind: Literal["put", "take"]


def _save(caller, body, kind, number=None):
    done = caller.store.batch(caller.list_id, body.request_id)
    if done is None:
        fields = body.model_dump(exclude_unset=True, exclude={"request_id", "kind"})
        if kind == "edit" and not fields:
            raise InvalidAction("empty")
        change = PotChange(caller.today, kind, number, checked(fields, caller.today))
        count_by_hand(caller, "edit", caller.settings.edits_per_day)
        done = caller.store.apply(caller.list_id, [], body.request_id, change)
    return ok(changes_view(*done))


@router.get("")
def goals(caller: Visitor):
    month = goal_view(caller.store.goal(caller.list_id), caller.language, caller.today)
    return ok(page(caller, month))


@router.post("")
def make(caller: Visitor, body: New):
    return _save(caller, body, "create")


@router.get("/{id}")
def detail(caller: Visitor, id: Id):
    p, rows = caller.store.pot_detail(caller.list_id, id, caller.today)
    moves = [{**r, "id": r["batch_id"], "amount": r["amount"] / 100} for r in rows]
    return ok({**view(p, caller.today, caller.language), "moves": moves})


@router.patch("/{id}")
def edit(caller: Visitor, id: Id, body: Edit):
    return _save(caller, body, "edit", id)


@router.delete("/{id}")
def remove(caller: Visitor, id: Id, request_id: Annotated[RequestId, Query()]):
    return _save(caller, Request(request_id=request_id), "remove", id)


@router.post("/{id}/moves")
def move(caller: Visitor, id: Id, body: Move):
    return _save(caller, body, body.kind, id)


@router.post("/{id}/first")
def pin(caller: Visitor, id: Id, body: Request):
    return _save(caller, body, "first", id)
