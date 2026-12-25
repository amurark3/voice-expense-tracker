"""Everything said out loud. The last audio of each kind is kept, so hearing it again is free."""
import base64
import hashlib
import json
from dataclasses import asdict
from datetime import timedelta

from fastapi import APIRouter, Request, Response

from app.caller import Caller, Visitor
from app.errors import ApiError, log_failure
from app.limits import count
from app.recording import speakable
from app.rules import week_start
from app.sarvam import SarvamUnavailable
from app.summary import week_facts, write_summary
from app.views import ok

router = APIRouter(prefix="/api")
MAX_SPOKEN = 400


def _key(*parts) -> str:
    return hashlib.sha256(json.dumps(parts, sort_keys=True).encode()).hexdigest()


def _spoken(caller: Caller, text: str, key: str) -> bytes:
    count(caller, "speech", caller.settings.recordings_per_day)
    audio = caller.sarvam.speak(text, caller.language)
    caller.store.save_speech(caller.list_id, key, audio)
    return audio


@router.post("/speech")
def speech(request: Request, caller: Visitor):
    text = speakable(caller.store, caller.list_id, caller.now)
    if text is None:
        raise ApiError("not_found")
    if len(text) > MAX_SPOKEN:
        raise ApiError("too_large")
    key = _key(caller.language, text)
    audio = caller.store.saved_speech(caller.list_id, key)
    if audio is None:
        with request.app.state.work.one("speech", caller.list_id):
            audio = _spoken(caller, text, key)
    return Response(audio, media_type="audio/mpeg")


@router.post("/summary")
def summary(request: Request, caller: Visitor):
    monday = week_start(caller.today)
    entries = caller.store.entries_between(caller.list_id, monday - timedelta(7), caller.today)
    facts = week_facts(entries, caller.today)
    if facts is None:
        return ok(None)
    key = _key(caller.language, asdict(facts))
    saved = caller.store.saved_summary(caller.list_id, key)
    if saved:
        return ok(_view(*saved))
    with request.app.state.work.one("summary", caller.list_id):
        count(caller, "summary", caller.settings.summaries_per_day)
        text = write_summary(facts, caller.language)
        try:
            audio = caller.sarvam.speak(text, caller.language)
        except SarvamUnavailable as error:
            log_failure(request.scope, error)
            return ok(_view(text, None))
        caller.store.save_summary(caller.list_id, key, text, audio)
    return ok(_view(text, audio))


def _view(text: str, audio: bytes | None) -> dict:
    return {"text": text, "audio": base64.b64encode(audio).decode() if audio else None}
