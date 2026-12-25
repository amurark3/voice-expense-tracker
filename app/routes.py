"""The API. Plain functions, so that Sarvam and SQLite never hold up the event loop."""
import base64
import hashlib
import json
from collections.abc import Callable
from dataclasses import asdict, replace
from datetime import datetime, timedelta
from typing import Annotated

from fastapi import APIRouter, Form, Path, Query, Request, Response, UploadFile
from pydantic import AfterValidator, BaseModel, Field, StringConstraints

from app.caller import COOKIE, Anyone, Caller, Visitor
from app.errors import ApiError, log_failure
from app.i18n import LANGUAGES
from app.limits import count, count_by_hand, count_new_visitor
from app.recording import handle, open_question, repeated, speakable
from app.rules import INDIA, OTHER, today_india, validate, week_start
from app.sarvam import SarvamUnavailable
from app.summary import week_facts, write_summary
from app.views import changes_view, ok, result_view, week_view

router = APIRouter(prefix="/api")
COOKIE_SECONDS = 400 * 24 * 60 * 60  # the longest browsers allow
MAX_TYPED = 500


def _offered(code: str) -> str:
    if code not in LANGUAGES:
        raise ValueError("language")
    return code


Id = Annotated[int, Path(ge=1, lt=2 ** 63)]
RequestId = Annotated[str, StringConstraints(min_length=1, max_length=64)]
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


def _now() -> datetime:
    return datetime.now(INDIA)


@router.get("/week")
def week(caller: Anyone):
    question = open_question(caller.store, caller.list_id, _now()) if caller.list_id else None
    return ok(week_view(caller.store, caller.list_id, caller.language, question, today_india()))


@router.put("/settings")
def settings(body: Language, caller: Anyone, response: Response):
    if caller.list_id is None:
        count_new_visitor(caller.settings, caller.store, caller.address, today_india())
        token, _ = caller.store.create_visitor(body.language)
        response.set_cookie(COOKIE, token, max_age=COOKIE_SECONDS, httponly=True, samesite="lax",
                            secure=caller.settings.secure_cookie)
    else:
        caller.store.set_language(caller.list_id, body.language)
    return ok({"language": body.language})


def _turn(request: Request, caller: Caller, request_id: str, hear: Callable[[], str]) -> dict:
    """Answers a re-sent request from what is stored, so it costs and saves nothing twice."""
    before = repeated(caller.store, caller.list_id, request_id)
    if before:
        return ok(result_view(before))
    count(caller, "recording", caller.settings.recordings_per_day, today_india(), request_id)
    with request.app.state.turns.of((caller.list_id, request_id)):
        before = repeated(caller.store, caller.list_id, request_id)
        if before:
            return ok(result_view(before))
        text = hear()
        if not any(map(str.isalnum, text)):
            raise ApiError("not_heard")
        return ok(result_view(handle(caller.store, caller.sarvam, caller.list_id, text,
                                     caller.language, request_id, _now())))


@router.post("/recordings")
def recordings(request: Request, caller: Visitor, audio: UploadFile, request_id: Annotated[RequestId, Form()]):
    sound = audio.file.read()

    def hear() -> str:
        try:
            return caller.sarvam.listen(sound, audio.content_type or "", caller.language).text
        except ValueError:
            raise ApiError("bad_audio") from None

    if not sound:
        raise ApiError("bad_audio")
    return _turn(request, caller, request_id, hear)


@router.post("/sentences")
def sentences(request: Request, caller: Visitor, body: Sentence):
    return _turn(request, caller, body.request_id, lambda: body.text)


@router.post("/entries")
def add(caller: Visitor, body: NewEntry):
    """Works without Sarvam."""
    raw = {**body.model_dump(exclude={"request_id"}), "type": "add", "user_named_category": body.category is not None}
    [action] = validate([raw], set(), caller.store.customs(caller.list_id), today_india())
    if body.category is None:
        remembered = caller.store.learned(caller.list_id).get(action.item.casefold(), OTHER)
        action = replace(action, category=remembered)
    done = caller.store.batch(caller.list_id, body.request_id)
    if done is None:
        count_by_hand(caller, today_india(), body.request_id)
        done = caller.store.apply(caller.list_id, [action], body.request_id)
    return ok(changes_view(*done))


def _apply(caller: Caller, raw: dict, request_id: str) -> dict:
    actions = validate([raw], {raw["entry_id"]}, caller.store.customs(caller.list_id), today_india())
    return ok(changes_view(*caller.store.apply(caller.list_id, actions, request_id)))


@router.patch("/entries/{entry_id}")
def edit(entry_id: Id, caller: Visitor, body: Edit):
    fields = body.model_dump(exclude={"request_id"})
    return _apply(caller, {**fields, "type": "change", "entry_id": entry_id,
                           "user_named_category": body.category is not None}, body.request_id)


@router.delete("/entries/{entry_id}")
def delete(entry_id: Id, caller: Visitor, request_id: Annotated[RequestId, Query()]):
    return _apply(caller, {"type": "delete", "entry_id": entry_id}, request_id)


@router.post("/batches/{batch_id}/undo")
def undo(batch_id: Id, caller: Visitor):
    caller.store.undo(caller.list_id, batch_id)
    return ok(None)


@router.delete("/talk")
def cancel(caller: Visitor):
    caller.store.clear_talk(caller.list_id)
    return ok(None)


@router.post("/speech")
def speech(caller: Visitor):
    text = speakable(caller.store, caller.list_id, _now())
    if text is None:
        raise ApiError("not_found")
    count(caller, "speech", caller.settings.recordings_per_day, today_india())
    return Response(caller.sarvam.speak(text, caller.language), media_type="audio/mpeg")


@router.post("/summary")
def summary(request: Request, caller: Visitor):
    today = today_india()
    entries = caller.store.entries_between(caller.list_id, week_start(today) - timedelta(7), today)
    facts = week_facts(entries, today)
    if facts is None:
        return ok(None)
    described = json.dumps([caller.language, asdict(facts)], sort_keys=True)
    facts_hash = hashlib.sha256(described.encode()).hexdigest()
    saved = caller.store.saved_summary(caller.list_id, facts_hash)
    if saved:
        return ok(_summary_view(*saved))
    count(caller, "summary", caller.settings.summaries_per_day, today)
    text = write_summary(facts, caller.language)
    try:
        audio = caller.sarvam.speak(text, caller.language)
    except SarvamUnavailable as error:
        log_failure(request.scope, error)
        return ok(_summary_view(text, None))
    caller.store.save_summary(caller.list_id, facts_hash, text, audio)
    return ok(_summary_view(text, audio))


def _summary_view(text: str, audio: bytes | None) -> dict:
    return {"text": text, "audio": base64.b64encode(audio).decode() if audio else None}
