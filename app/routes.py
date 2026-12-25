"""The API. Plain functions, so that Sarvam and the database never hold up the event loop."""
from dataclasses import replace
from typing import Annotated

from fastapi import APIRouter, Depends, Form, Path, Query, Request, Response, UploadFile
from pydantic import AfterValidator, BaseModel, Field, StringConstraints

from app.caller import COOKIE, Anyone, Caller, Visitor
from app.errors import ApiError
from app.i18n import LANGUAGES
from app.limits import count_by_hand, count_new_visitor
from app.recording import open_question
from app.rules import OTHER, Action, validate
from app.sarvam import AUDIO_TYPES
from app.store import Entry
from app.turns import Work, take_turn
from app.views import changes_view, ok, result_view, week_view

router = APIRouter(prefix="/api")
COOKIE_SECONDS = 400 * 24 * 60 * 60  # the longest browsers allow
MAX_TYPED = 500


def _offered(code: str) -> str:
    if code not in LANGUAGES:
        raise ValueError("language")
    return code


Id = Annotated[int, Path(ge=1, lt=2 ** 63)]
# Postgres cannot store a zero character.
RequestId = Annotated[str, StringConstraints(min_length=1, max_length=64, pattern=r"^[^\x00]+$")]
Text = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=MAX_TYPED)]
Amount = Annotated[float, Field(strict=True)]


class Language(BaseModel):
    language: Annotated[str, AfterValidator(_offered)]


class Sentence(BaseModel):
    text: Text
    request_id: RequestId


class NewEntry(BaseModel):
    request_id: RequestId
    item: Text
    amount: Amount
    category: Text | None = None
    date: str | None = None


class Edit(BaseModel):
    request_id: RequestId
    item: Text | None = None
    amount: Amount | None = None
    category: Text | None = None
    date: str | None = None


def _work(request: Request) -> Work:
    return request.app.state.work


Working = Annotated[Work, Depends(_work)]


def _set_cookie(response: Response, caller: Caller, token: str) -> None:
    """Set again on every visit, so that a list in use never expires."""
    response.set_cookie(COOKIE, token, max_age=COOKIE_SECONDS, httponly=True, samesite="lax",
                        secure=caller.settings.secure_cookie)


@router.get("/week")
def week(caller: Anyone, response: Response):
    question = None
    if caller.list_id is not None:
        _set_cookie(response, caller, caller.token)
        question = open_question(caller.store, caller.list_id, caller.now)
    return ok(week_view(caller.store, caller.list_id, caller.language, question, caller.today))


@router.put("/settings")
def settings(body: Language, caller: Anyone, response: Response):
    token = caller.token
    if caller.list_id is None:
        count_new_visitor(caller)
        token, _ = caller.store.create_visitor(body.language)
    else:
        caller.store.set_language(caller.list_id, body.language)
    _set_cookie(response, caller, token)
    return ok({"language": body.language})


@router.post("/recordings")
def recordings(work: Working, caller: Visitor, audio: UploadFile, request_id: Annotated[RequestId, Form()]):
    sound = audio.file.read()
    kind = (audio.content_type or "").split(";")[0].strip().lower()
    # Checked before anything is counted.
    if not sound or kind not in AUDIO_TYPES:
        raise ApiError("bad_audio")

    def hear() -> str:
        try:
            return caller.sarvam.listen(sound, kind, caller.language).text
        except ValueError:
            raise ApiError("bad_audio") from None

    return ok(result_view(take_turn(work, caller, request_id, hear)))


@router.post("/sentences")
def sentences(work: Working, caller: Visitor, body: Sentence):
    return ok(result_view(take_turn(work, caller, body.request_id, lambda: body.text)))


@router.post("/entries")
def add(caller: Visitor, body: NewEntry):
    """Works without Sarvam."""
    [action] = _validated(caller, {**_fields(body), "type": "add"})
    if body.category is None:
        remembered = caller.store.learned(caller.list_id).get(action.item.casefold(), OTHER)
        action = replace(action, category=remembered)
    done = caller.store.batch(caller.list_id, body.request_id)
    if done is None:
        count_by_hand(caller, "by_hand", caller.settings.by_hand_per_day)
        done = caller.store.apply(caller.list_id, [action], body.request_id)
    return ok(changes_view(*done))


def _fields(body: NewEntry | Edit) -> dict:
    return {**body.model_dump(exclude={"request_id"}), "user_named_category": body.category is not None}


def _validated(caller: Caller, raw: dict) -> list[Action]:
    customs = caller.store.customs(caller.list_id) if raw.get("category") else []
    return validate([raw], {raw.get("entry_id")}, customs, caller.today)


def _changes_nothing(action: Action, entry: Entry) -> bool:
    wanted = ((action.item, entry.item), (action.amount_paise, entry.amount_paise), (action.day, entry.day),
              (action.category, entry.category))
    # Picking the category the app had guessed makes it the user's own choice.
    return (action.type == "change" and all(new in (None, old) for new, old in wanted)
            and (action.category is None or entry.by_user))


def _edit(caller: Caller, raw: dict, request_id: str) -> dict:
    [action] = _validated(caller, raw)
    done = caller.store.batch(caller.list_id, request_id)
    if done is None:
        if _changes_nothing(action, caller.store.entry(caller.list_id, action.entry_id)):
            return ok(changes_view(None, ()))
        count_by_hand(caller, "edit", caller.settings.edits_per_day)
        done = caller.store.apply(caller.list_id, [action], request_id)
    return ok(changes_view(*done))


@router.patch("/entries/{entry_id}")
def edit(entry_id: Id, caller: Visitor, body: Edit):
    return _edit(caller, {**_fields(body), "type": "change", "entry_id": entry_id}, body.request_id)


@router.delete("/entries/{entry_id}")
def delete(entry_id: Id, caller: Visitor, request_id: Annotated[RequestId, Query()]):
    return _edit(caller, {"type": "delete", "entry_id": entry_id}, request_id)


@router.post("/batches/{batch_id}/undo")
def undo(batch_id: Id, caller: Visitor):
    caller.store.undo(caller.list_id, batch_id)
    return ok(None)


@router.delete("/talk")
def cancel(caller: Visitor):
    caller.store.clear_talk(caller.list_id)
    return ok(None)
