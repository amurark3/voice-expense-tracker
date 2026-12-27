"""Everything said out loud. The last audio of each kind is kept, so hearing it again is free."""
import hashlib
import json
from datetime import timedelta
from typing import Annotated

from fastapi import APIRouter, Query, Request, Response

from app.caller import Caller, Visitor
from app.chat_voice import clip
from app.errors import ApiError, log_failure
from app.gullak_story import gullak_line, with_shown_name
from app.limits import count
from app.recording import speakable
from app.routes import Checked, Id
from app.rules import week_start
from app.sarvam import SarvamUnavailable
from app.story import Line, script, shown, was_hard, write_story
from app.summary import told_names, week_facts, write_summary
from app.views import ok
from app.wording import sentence

router = APIRouter(prefix="/api")
MAX_SPOKEN = 400
NO_SOUND_YET = b""
ID_LENGTH = 16
SpokenId = Annotated[str | None, Query(alias="id", pattern=rf"^[0-9a-f]{{{ID_LENGTH}}}$")]
LOOK_BACK = timedelta(60)  # far enough to know someone who skipped a week


def _key(*parts) -> str:
    return hashlib.sha256(json.dumps(parts, sort_keys=True).encode()).hexdigest()


def _spoken(caller: Caller, text: str, key: str) -> bytes:
    count(caller, "speech", caller.settings.recordings_per_day)
    audio = caller.sarvam.speak(text, caller.language)
    caller.store.save_speech(caller.list_id, key, audio)
    return audio


@router.post("/chat/{id}/speech")
def turn_speech(request: Request, caller: Visitor, id: Id):
    return Response(clip(caller, id, request.app.state.work), media_type="audio/mpeg")


@router.post("/speech")
def speech(request: Request, caller: Visitor):
    text = speakable(caller.store, caller.list_id, caller.now)
    if text is None:
        raise ApiError("not_found")
    return _read_out(request, caller, text)


@router.post("/goal/check/speech")
def goal_check_speech(request: Request, caller: Visitor, checked: Checked, wanted: SpokenId = None):
    """The sentence of the same check, read aloud. Only its sound is kept."""
    if wanted is not None and wanted != checked["id"]:
        raise ApiError("not_found")
    return _read_out(request, caller, checked["text"])


def _read_out(request: Request, caller: Caller, text: str) -> Response:
    if len(text) > MAX_SPOKEN:
        raise ApiError("too_large")
    key = _key(caller.language, text)
    audio = caller.store.saved_speech(caller.list_id, key)
    if audio is None:
        with request.app.state.work.one("speech", caller.list_id):
            audio = _spoken(caller, text, key)
    return Response(audio, media_type="audio/mpeg")


def _summary_key(request: Request, caller: Caller) -> tuple[str, bool]:
    """Where the text shown last is kept, and whether it is a story."""
    is_story = request.app.state.performer is not None
    return f"{'story' if is_story else 'plain'} {caller.language}", is_story


def _summary_id(text: str) -> str:
    """Names one text, so that its sound is never taken for that of another."""
    return _key("summary", text)[:ID_LENGTH]


def _plainly(line: Line | None, language: str) -> str | None:
    """The first wording of a line of the story, for the plain summary."""
    return line and shown(sentence(script(language)[line.part][0], line.numbers, **line.names))


@router.post("/summary")
def summary(request: Request, caller: Visitor):
    """The text at once. Its sound takes longer and is a request of its own."""
    entries = caller.store.entries_between(caller.list_id, week_start(caller.today) - LOOK_BACK, caller.today)
    facts = week_facts(entries, caller.today)
    if facts is None:
        return ok(None)
    key, is_story = _summary_key(request, caller)
    line = gullak_line(caller.store.goal(caller.list_id), entries, caller.today, was_hard(facts))
    names = caller.store.shown_names(caller.list_id, caller.language,
                                     [*told_names(facts), *(line.names.values() if line else ())])
    line = with_shown_name(line, names)
    text = (write_story(facts, caller.language, names=names, gullak=line) if is_story
            else write_summary(facts, caller.language, names, _plainly(line, caller.language)))
    saved = caller.store.saved_summary(caller.list_id, key)
    if saved is None or saved[0] != text:
        caller.store.save_summary(caller.list_id, key, text, NO_SOUND_YET)
    return ok({"id": _summary_id(text), "text": shown(text) if is_story else text, "story": is_story})


def _last_summary(caller: Caller, key: str, wanted: str | None = None) -> tuple[str, bytes]:
    """The text shown last and its sound. Not found when that is no longer the wanted text."""
    saved = caller.store.saved_summary(caller.list_id, key)
    if saved is None or wanted not in (None, _summary_id(saved[0])):
        raise ApiError("not_found")
    return saved


@router.post("/summary/audio")
def summary_audio(request: Request, caller: Visitor, wanted: SpokenId = None):
    """The sound of the text with this ID, even if the expenses have changed since.

    A page opened before IDs existed sends none and gets the sound of the text shown last."""
    key, is_story = _summary_key(request, caller)
    _, audio = _last_summary(caller, key, wanted)
    if not audio:
        with request.app.state.work.one("summary", caller.list_id):
            # Another tap may have finished in the meantime.
            text, audio = _last_summary(caller, key, wanted)
            if not audio:
                count(caller, "summary", caller.settings.summaries_per_day)
                audio = _performed(request, caller, text) if is_story else None
                audio = audio or caller.sarvam.speak(shown(text) if is_story else text, caller.language)
                # A newer text may have been shown while this one was read.
                if _last_summary(caller, key)[0] == text:
                    caller.store.save_summary(caller.list_id, key, text, audio)
    return Response(audio, media_type="audio/mpeg")


def _performed(request: Request, caller: Caller, story: str) -> bytes | None:
    """None when the story voice rests or fails, or the visitor has heard enough of it today."""
    performer = request.app.state.performer
    if not performer.ready:
        return None
    try:
        count(caller, "story", caller.settings.stories_per_day)
    except ApiError:
        return None
    try:
        return performer.perform(story, caller.language)
    except SarvamUnavailable as error:
        log_failure(request.scope, error)
        return None
