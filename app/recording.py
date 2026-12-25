"""One turn of the conversation: what was said becomes saved changes, an answer or a question."""
from dataclasses import dataclass, replace
from datetime import datetime, timedelta

from app.answers import answer
from app.interpret import Understood, interpret
from app.rules import INDIA
from app.store import Change

MAX_QUESTIONS = 3
QUESTION_LASTS = timedelta(minutes=5)
REACH = timedelta(days=14)
MAX_ENTRIES = 50


@dataclass(frozen=True)
class Result:
    kind: str  # saved, answered, ask or gave_up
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
    """The open question, or the latest answer."""
    talk = store.get_talk(list_id)
    if _is_open(talk, now):
        return talk["question"]
    return talk["answer"] if talk else None


def repeated(store, list_id: int, request_id: str) -> Result | None:
    """What this request led to before. Raises Gone when that was undone."""
    batch_id, changes = store.batch(list_id, request_id) or (None, ())
    talk = store.get_talk(list_id)
    if talk and talk["request_id"] == request_id:
        return Result(talk["kind"], talk["question"], talk["answer"], batch_id, tuple(changes), talk["transcript"])
    return Result("saved", batch_id=batch_id, changes=tuple(changes)) if batch_id else None


def _remember(store, list_id: int, request_id: str, now: datetime, result: Result,
              messages: tuple = (), asked: int = 0) -> Result:
    store.set_talk(list_id, {
        "request_id": request_id, "at": now.isoformat(), "kind": result.kind, "question": result.question,
        "answer": result.answer, "transcript": result.transcript, "messages": messages, "asked": asked})
    return result


def _finish(store, sarvam, list_id: int, understood: Understood, language: str, request_id: str, today) -> Result:
    result = Result("answered")
    # Saved first, so that the answer counts what was just said.
    if understood.actions:
        batch_id, changes = store.apply(list_id, understood.actions, request_id)
        result = Result("saved", batch_id=batch_id, changes=tuple(changes))
    if understood.lookup:
        result = replace(result, answer=answer(sarvam, store, list_id, understood.lookup, language, today))
    return result


def handle(store, sarvam, list_id: int, text: str, language: str, request_id: str, now: datetime) -> Result:
    before = repeated(store, list_id, request_id)
    if before:
        return before
    talk = store.get_talk(list_id)
    earlier, asked = (talk["messages"], talk["asked"]) if _is_open(talk, now) else ([], 0)
    today = now.astimezone(INDIA).date()
    understood = interpret(sarvam, text, language, store.entries(list_id, today - REACH, MAX_ENTRIES),
                           store.customs(list_id), store.learned(list_id), earlier, today)
    if understood.question is None:
        result = _finish(store, sarvam, list_id, understood, language, request_id, today)
        return _remember(store, list_id, request_id, now, replace(result, transcript=text))
    if asked >= MAX_QUESTIONS:
        return _remember(store, list_id, request_id, now, Result("gave_up", transcript=text))
    messages = (*earlier, {"role": "user", "content": text},
                {"role": "assistant", "content": understood.question})
    result = Result("ask", question=understood.question, transcript=text)
    return _remember(store, list_id, request_id, now, result, messages, asked + 1)
