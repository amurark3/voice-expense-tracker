"""Read or erase my conversation. No model calls or metering on either route."""
from typing import Annotated

from fastapi import APIRouter, Query

from app.caller import Visitor
from app.chat_undo import undo_try
from app.history import history
from app.i18n import strings
from app.recording import open_question
from app.routes import Id
from app.views import ok
from app.wording import untagged

router = APIRouter(prefix="/api")


def _after_finding(turn, talk, last, words):
    offered = talk and talk.get("habit") or {}
    # No try can start before they said what they are saving for.
    lines = [words["hpage_try"]] if offered.get("plan") and not offered.get("goal_question") else []
    if last.get("intent") != "why":
        lines.insert(0, words["convo_why"])
    other = next((name for number, name in last.get("names", ()) if number != turn["habit"]["id"]), None)
    if other:
        lines.append(words["convo_and"].format(name=untagged(other)))
    return lines[:2]


def _suggest(turn, talk, recent, words):
    if not recent:
        return []
    if turn.get("habit"):
        return _after_finding(turn, talk, recent[-1], words)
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


@router.post("/chat/{id}/undo-try")
def undo(caller: Visitor, id: Id):
    undo_try(caller, id)
    return ok(None)


@router.delete("/chat")
def clear(caller: Visitor):
    caller.store.erase_history(caller.list_id)
    return ok(None)
