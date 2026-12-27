"""Read or erase my conversation. No model calls or metering on either route."""
from typing import Annotated

from fastapi import APIRouter, Query

from app.caller import Visitor
from app.history import history
from app.i18n import strings
from app.recording import open_question
from app.views import ok

router = APIRouter(prefix="/api")


def _suggest(turn, talk, recent, words):
    if not recent:
        return []
    if turn.get("habit"):
        keys = ["convo_why"]
        if talk and (talk.get("habit") or {}).get("plan"):
            keys.append("hpage_try")
        else:
            keys.append("convo_more")
    elif turn.get("question"):
        return []
    elif turn.get("try") or turn.get("pot", None) and turn["pot"]["after"]:
        keys = ["convo_progress", "convo_save"]
    elif turn.get("spent") and turn["spent"]["count"]:
        keys = ["convo_why", "convo_save"]
    else:
        keys = ["convo_save"]
    return [words[k] for k in keys]


@router.get("/chat")
def read(caller: Visitor, before: Annotated[int | None, Query(gt=0, lt=2**63)] = None):
    page = history(caller.store, caller.list_id, caller.today, before)
    if before is None and page["turns"]:
        talk, recent = caller.store.conversation(caller.list_id, caller.now)
        top = page["turns"][0]
        top["suggestions"] = _suggest(top, talk, recent, strings(caller.language))
    return ok({**page, "question": open_question(caller.store, caller.list_id, caller.now)})


@router.delete("/chat")
def clear(caller: Visitor):
    caller.store.erase_history(caller.list_id)
    return ok(None)
