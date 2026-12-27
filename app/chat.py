"""Read or erase my conversation. No model calls or metering on either route."""
from typing import Annotated

from fastapi import APIRouter, Query

from app.caller import Visitor
from app.history import history
from app.recording import open_question
from app.views import ok

router = APIRouter(prefix="/api")


@router.get("/chat")
def read(caller: Visitor, before: Annotated[int | None, Query(gt=0, lt=2**63)] = None):
    page = history(caller.store, caller.list_id, caller.today, before)
    return ok({**page, "question": open_question(caller.store, caller.list_id, caller.now)})


@router.delete("/chat")
def clear(caller: Visitor):
    caller.store.erase_history(caller.list_id)
    return ok(None)
