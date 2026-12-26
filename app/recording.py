"""One turn of the conversation: what was said becomes saved changes, an answer or a question."""
from dataclasses import dataclass
from datetime import datetime, timedelta

from app.answers import answer
from app.i18n import strings
from app.interpret import Understood, interpret
from app.rules import INDIA
from app.store import Change, Gone

MAX_QUESTIONS = 3
QUESTION_LASTS = timedelta(minutes=5)
REACH = timedelta(days=14)
MAX_ENTRIES = 50


@dataclass(frozen=True)
class Result:
    kind: str  # saved, answered, ask, gave_up, off_topic or not_found
    question: str | None = None
    answer: str | None = None
    batch_id: int | None = None
    changes: tuple[Change, ...] = ()
    transcript: str | None = None


def _is_open(talk: dict | None, now: datetime) -> bool:
    return bool(talk and talk["question"]) and now - datetime.fromisoformat(talk["at"]) < QUESTION_LASTS


def open_question(store, list_id: int, now: datetime) -> str | None:
    talk = store.get_talk(list_id)
    return talk["question"] if _is_open(talk, now) else None


def speakable(store, list_id: int, now: datetime) -> str | None:
    """The latest answer, the open question, or both when a fixed sentence came before the reply."""
    return " ".join(filter(None, (store.last_answer(list_id), open_question(store, list_id, now)))) or None


def repeated(store, list_id: int, request_id: str) -> Result | None:
    """What this request led to before. Raises Gone when that was undone or cancelled."""
    return _read(request_id, *store.outcome(list_id, request_id))


def _read(request_id: str, result: dict | None, saved) -> Result | None:
    batch_id, changes = saved or (None, ())
    if result is None:
        return Result("saved", batch_id=batch_id, changes=tuple(changes)) if batch_id else None
    if result["kind"] == "cancelled":
        raise Gone(request_id)
    return Result(**result, batch_id=batch_id, changes=tuple(changes))


def _outcome(understood: Understood, text: str, earlier: list[dict], asked: int, now: datetime):
    """The result to keep, and the conversation that stays open."""
    result = {"kind": "saved" if understood.actions else "answered", "transcript": text}
    if understood.question is None:
        return result, None
    if asked >= MAX_QUESTIONS:
        return {**result, "kind": "gave_up"}, None
    messages = [*earlier, {"role": "user", "content": text},
                {"role": "assistant", "content": understood.question}]
    talk = {"question": understood.question, "at": now.isoformat(), "messages": messages, "asked": asked + 1,
            "which_entry": understood.which_entry, "correcting": understood.correcting,
            "doubted": sorted(understood.doubted)}
    return {**result, "kind": "ask", "question": understood.question}, talk


def _after_not_found(talk: dict | None) -> dict | None:
    """The question that stays open. One about which entry is meant is over; any other counts once more."""
    if not talk or talk.get("which_entry") or talk["asked"] >= MAX_QUESTIONS:
        return None
    return {**talk, "asked": talk["asked"] + 1}


def handle(store, sarvam, list_id: int, text: str, language: str, request_id: str, now: datetime,
           version: int | None = None) -> Result:
    """One turn. If the conversation is no longer at the given version, the turn was cancelled."""
    if version is None:
        version = store.talk_version(list_id)
        before = repeated(store, list_id, request_id)
        if before:
            return before
    talk = store.get_talk(list_id)
    talk = talk if _is_open(talk, now) else None
    earlier, asked = (talk["messages"], talk["asked"]) if talk else ([], 0)
    today = now.astimezone(INDIA).date()
    # Only names that are known already, so that nothing waits for a translation.
    customs, shown = store.vocabulary(list_id, language, today - REACH)
    understood = interpret(sarvam, text, language, store.entries(list_id, today - REACH, MAX_ENTRIES),
                           customs, store.learned(list_id), earlier, today,
                           correcting=bool(talk and (talk.get("correcting") or talk.get("which_entry"))), shown=shown,
                           doubted=frozenset(talk.get("doubted", ()) if talk else ()))
    fixed = "off_topic" if understood.off_topic else "not_found" if understood.not_found else None
    if fixed:
        # Nothing is saved, and most questions that are open stay so.
        talk = _after_not_found(talk) if understood.not_found else talk
        result = {"kind": fixed, "transcript": text, "answer": strings(language)[fixed],
                  "question": talk and talk["question"]}
        return _read(request_id, *store.end_turn(list_id, request_id, version, result, talk, [], store.edits(list_id)))
    result, still_open = _outcome(understood, text, earlier, asked, now)

    def said() -> tuple[str, int]:
        """The answer, and the number of edits it is based on."""
        edits = store.edits(list_id)
        # A change that was just saved must be confirmed at once, so then only names known already are translated.
        return answer(sarvam, store, list_id, understood.lookup, language, today,
                      not understood.actions), edits

    edits = None
    if understood.lookup and not understood.actions:
        text_said, edits = said()
        result = {**result, "answer": text_said}
    ended = store.end_turn(list_id, request_id, version, result, still_open, understood.actions, edits)
    # Raises when the turn was cancelled, before anything is answered.
    done = _read(request_id, *ended)
    if understood.lookup and understood.actions:
        # Answered only now, so that it counts what was just saved.
        store.add_answer(list_id, request_id, version + 1, *said())
        return repeated(store, list_id, request_id)
    return done
