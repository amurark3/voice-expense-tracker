"""Turns what was said into proposed actions, a question to ask, or a lookup."""
import json
import re
import time
from dataclasses import dataclass, replace
from datetime import date
from functools import partial

from app.checks import doubts, refusal
from app.instructions import LANGUAGE_NAMES, QUESTION_SCHEMA, SCHEMA, instructions, same_thing  # noqa: F401
from app.rules import CATEGORIES, MAX_ITEM, OTHER, Action, InvalidAction, validate
from app.sarvam import SarvamUnavailable
from app.speech import Speech, exact, spoken_numbers
from app.store import Entry
from app.targets import About, read_about, reprices, unnamed, unsettled

ATTEMPTS = 2
MAX_CALLS = 3
MAX_QUESTION = 200
DEADLINE_SECONDS = 20
CALL_SECONDS = 6
RETRY_WAIT = 1
RETRY_NEEDS = 5
FIELD_NAMES = {"amount", "item", "category", "date"}
ENTRY_ID = re.compile(r"(?<![a-z])ids?\s*[:#=]?\s*\d", re.IGNORECASE)
ISO_DATE = re.compile(r"\d{4}-\d{2}-\d{2}")


class NotUnderstood(Exception):
    """The model gave nothing usable, even after a retry."""


@dataclass(frozen=True)
class Lookup:
    start: date
    end: date
    category: str | None
    item: str | None


@dataclass(frozen=True)
class Understood:
    actions: list[Action]
    question: str | None
    lookup: Lookup | None


def _name(value) -> str | None:
    """A cleaned item name, or None when empty or only a field name."""
    name = " ".join(str(value or "").split())[:MAX_ITEM]
    return None if name.casefold() in FIELD_NAMES or not name else name


def _shows_id(question: str, speech: Speech) -> bool:
    """Whether a number in it is an entry's id, and neither an amount nor something that was said."""
    ids = {e.id * 100 for e in speech.entries}
    known = exact(spoken_numbers([*speech.texts, *(e.item for e in speech.entries)]))
    amounts = {e.amount_paise for e in speech.entries}
    return bool(ENTRY_ID.search(question) or exact(spoken_numbers([question])) & ids - known - amounts)


def _question(value, speech: Speech) -> str:
    if (not isinstance(value, str) or not value.strip() or len(value.strip()) > MAX_QUESTION
            or ISO_DATE.search(value) or _shows_id(value, speech)):
        raise InvalidAction("bad question")
    return value.strip()


def _lookup(raw, customs: list[str], today: date) -> Lookup | None:
    if raw is None:
        return None
    try:
        start = date.fromisoformat(raw["start"])
        end = min(date.fromisoformat(raw["end"]), today)
    except (KeyError, TypeError, ValueError) as error:
        raise InvalidAction("lookup date") from error
    if start > end:
        raise InvalidAction("lookup range")
    wanted = str(raw.get("category") or "").strip().casefold()
    category = next((c for c in [*CATEGORIES, *customs] if c.casefold() == wanted), None)
    return Lookup(start, end, category, _name(raw.get("item")))


def _adjust_add(action: Action, learned: dict[str, str]) -> Action:
    remembered = learned.get(action.item.casefold())
    if remembered and (not action.by_user or action.category == OTHER):
        return replace(action, category=remembered, by_user=False)
    return action


def _adjust_change(action: Action, old: Entry, learned: dict[str, str]) -> Action:
    """The category moves only when the person named one or the item is now different."""
    renamed = action.item is not None and action.item.casefold() != old.item.casefold()
    moved = renamed or action.amount_paise not in (None, old.amount_paise) or action.day not in (None, old.day)
    # The model sometimes flags "other" on a correction that names no category.
    if action.by_user and not (action.category == OTHER and moved):
        return action
    category = None
    if renamed:
        guess = None if action.category == OTHER else action.category
        category = learned.get(action.item.casefold(), guess)
    if (action.item, action.amount_paise, category, action.day) == (None, None, None, None):
        raise InvalidAction("nothing to change")
    return replace(action, category=category, by_user=False)


def _adjust(action: Action, entries: list[Entry], learned: dict[str, str]) -> Action:
    if action.type == "add":
        return _adjust_add(action, learned)
    if action.type == "change":
        return _adjust_change(action, next(e for e in entries if e.id == action.entry_id), learned)
    return action


def _actions(raw, entries: list[Entry], customs: list[str], learned: dict[str, str], today: date) -> list[Action]:
    if not isinstance(raw, list) or not all(isinstance(a, dict) for a in raw):
        raise InvalidAction("actions")
    cleaned = [{**a, "item": _name(a.get("item"))} for a in raw]
    checked = validate(cleaned, {e.id for e in entries}, customs, today)
    return [_adjust(action, entries, learned) for action in checked]


def _parse(reply: str, speech: Speech, customs: list[str], learned: dict[str, str]) -> Understood:
    data = json.loads(reply)
    if not isinstance(data, dict) or data.get("status") not in ("done", "ask"):
        raise InvalidAction("status")
    if data["status"] == "ask":
        return Understood([], _question(data.get("question"), speech), None)
    actions = _actions(data.get("actions"), speech.entries, customs, learned, speech.today)
    lookup = _lookup(data.get("lookup"), customs, speech.today)
    if not actions and lookup is None:
        raise InvalidAction("done with nothing to do")
    return Understood(actions, None, lookup)


def _correction(reply: str, reason: Exception) -> list[dict]:
    return [{"role": "assistant", "content": reply},
            {"role": "user", "content": f"That reply was rejected ({reason}). Reply again, following the rules."}]


class _Model:
    """Asks the model, with one time limit and one number of calls shared by all that a sentence needs."""

    def __init__(self, sarvam):
        self.sarvam, self.calls_left = sarvam, MAX_CALLS
        self.deadline = time.monotonic() + DEADLINE_SECONDS

    def _call(self, messages: list[dict], schema: dict) -> str:
        if not self.calls_left:
            raise NotUnderstood("too many calls")
        left = self.deadline - time.monotonic()
        if left <= 0:
            raise SarvamUnavailable("ask: out of time")
        reply = self.sarvam.ask(messages, schema, min(left, CALL_SECONDS))
        # A request that failed does not count.
        self.calls_left -= 1
        return reply

    def ask(self, messages: list[dict], schema: dict = SCHEMA) -> str:
        try:
            return self._call(messages, schema)
        except SarvamUnavailable as error:
            if not error.retryable or self.deadline - time.monotonic() < RETRY_NEEDS:
                raise
        time.sleep(RETRY_WAIT)
        return self._call(messages, schema)


def _valid_reply(model: _Model, messages: list[dict], parse) -> tuple[Understood, list[dict]]:
    """The first usable reply, and the conversation including it."""
    for _ in range(ATTEMPTS):
        reply = model.ask(messages)
        try:
            return parse(reply), [*messages, {"role": "assistant", "content": reply}]
        except (ValueError, TypeError) as error:
            rejected = str(error)
            messages = [*messages, *_correction(str(reply), error)]
    raise NotUnderstood(rejected)


def _ask_user(model: _Model, messages: list[dict], reason: str, speech: Speech) -> Understood:
    """Nothing proposed is safe to save, so only a question will do."""
    order = (f"That cannot be saved. {reason}\n"
             "Reply with one short question for the person that clears this up, following the rules for questions.")
    reply = model.ask([*messages, {"role": "user", "content": order}], QUESTION_SCHEMA)
    try:
        return Understood([], _question(json.loads(reply)["question"], speech), None)
    except (ValueError, TypeError, KeyError):
        pass
    # Raised out here so that the model's text does not stay attached.
    raise NotUnderstood("no usable question")


def _wrong_entry(model: _Model, actions: list[Action], speech: Speech) -> str:
    """Why an entry may not be the one meant, or nothing."""
    names = unnamed(actions, speech)
    if not names and not any(reprices(action, speech) for action in actions):
        return unsettled(actions, About(None), speech)
    system, schema = same_thing(names, bool(speech.talk))
    # The earlier reply is left out, so that the model does not simply agree with itself.
    reply = model.ask([{"role": "system", "content": system}, *speech.talk,
                       {"role": "user", "content": speech.text}], schema)
    return unsettled(actions, read_about(reply, names), speech)


def interpret(sarvam, text: str, language: str, entries: list[Entry], customs: list[str],
              learned: dict[str, str], talk: list[dict], today: date) -> Understood:
    speech, model = Speech(text, talk, entries, today), _Model(sarvam)
    messages = [{"role": "system", "content": instructions(language, entries, customs, today)},
                *talk, {"role": "user", "content": text}]
    parse = partial(_parse, speech=speech, customs=customs, learned=learned)
    first, messages = _valid_reply(model, messages, parse)
    unclear = _wrong_entry(model, first.actions, speech)
    if unclear:
        return _ask_user(model, messages, unclear, speech)
    doubt = doubts(first, speech)
    if not doubt:
        return first
    check = {"role": "user", "content": f"Check before this is saved. {doubt}"}
    second, messages = _valid_reply(model, [*messages, check], parse)
    unsafe = "" if second.question else refusal(first.actions, second.actions, speech)
    return _ask_user(model, messages, unsafe, speech) if unsafe else second
