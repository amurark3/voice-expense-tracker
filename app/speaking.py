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
from app.story import shown, write_story
from app.summary import Facts, week_facts, write_summary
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
    """Told as a story when that is possible, and otherwise as a plain summary."""
    monday = week_start(caller.today)
    entries = caller.store.entries_between(caller.list_id, monday - timedelta(7), caller.today)
    facts = week_facts(entries, caller.today)
    if facts is None:
        return ok(None)
    performer = request.app.state.performer
    story_key = _key("story", monday.isoformat(), caller.language, asdict(facts))
    # A plain summary that stands in for a story is kept only for the day, so that the story gets another chance.
    plain_key = _key(caller.language, asdict(facts), caller.today.isoformat() if performer else None)
    for key, story in ((story_key, True), (plain_key, False)):
        saved = caller.store.saved_summary(caller.list_id, key)
        if saved:
            return ok(_view(*saved, story))
    with request.app.state.work.one("summary", caller.list_id):
        count(caller, "summary", caller.settings.summaries_per_day)
        return ok(_story(request, caller, facts, story_key) or _plain(request, caller, facts, plain_key))


def _story(request: Request, caller: Caller, facts: Facts, key: str) -> dict | None:
    """None when there is no story voice, it failed, or the visitor has heard enough stories today."""
    performer = request.app.state.performer
    if performer is None or not performer.ready:
        return None
    try:
        count(caller, "story", caller.settings.stories_per_day)
    except ApiError:
        return None
    story = write_story(facts, caller.language, week_start(caller.today))
    try:
        audio = performer.perform(story, caller.language)
    except SarvamUnavailable as error:
        log_failure(request.scope, error)
        return None
    text = shown(story)
    caller.store.save_summary(caller.list_id, key, text, audio)
    return _view(text, audio, story=True)


def _plain(request: Request, caller: Caller, facts: Facts, key: str) -> dict:
    text = write_summary(facts, caller.language)
    try:
        audio = caller.sarvam.speak(text, caller.language)
    except SarvamUnavailable as error:
        log_failure(request.scope, error)
        return _view(text, None, story=False)
    caller.store.save_summary(caller.list_id, key, text, audio)
    return _view(text, audio, story=False)


def _view(text: str, audio: bytes | None, story: bool) -> dict:
    return {"text": text, "audio": base64.b64encode(audio).decode() if audio else None, "story": story}
