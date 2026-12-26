"""Turns what was said into proposed actions, a question to ask, or a lookup."""
import json
import time
from dataclasses import dataclass, replace
from datetime import date
from functools import partial

from app.checks import doubts, not_found_doubt, refusal
from app.instructions import (  # noqa: F401
    ABOUT_EXPENSE, ALTERS, ASKS, CLEARLY_CORRECTION, CORRECTION, LANGUAGE_NAMES, MAYBE_ALTERS, NAMES_ONLY, NOT_ASKING,
    NOT_CORRECTION, NOT_LISTED, QUESTION_SCHEMA, SCHEMA, SURELY_NOT, instructions, listed_questions,
    message_questions)
from app.metered import CallsUsedUp
from app.questions import clean_question
from app.rules import CATEGORIES, MAX_ITEM, OTHER, Action, InvalidAction, validate
from app.sarvam import BACKUP_MODEL, DECIDE_SECONDS, MAIN_MODEL, SarvamUnavailable
from app.speech import Speech, exact, spoken_numbers
from app.store import Entry
from app.targets import Target, names_asked, names_doubt, overlap, placed, places_asked, targets, unseen
from app.which import message_asked, names_known, not_listed, read_about, unsettled

ATTEMPTS = 2
MAX_CALLS = 3
DEADLINE_SECONDS = 20
# The main model usually takes about 1 s, so after 3 s the backup is the quicker way to an answer.
MAIN_SECONDS = 3
BACKUP_SECONDS = 6
BACKUP_NEEDS = 5
# Once the checks have taken this long, no other is started: an answer is better than a longer wait.
CHECKING_SECONDS = 2
FIELD_NAMES = {"amount", "item", "category", "date"}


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
    off_topic: bool = False
    not_found: bool = False
    which_entry: bool = False  # the question is about which entry to change or remove
    correcting: bool = False  # the question may be about a change or removal, so its answer may buy nothing unchecked


ALTERING = ("Check before they are told that you only do expenses. They seem to ask to change or remove something. If it could "
            'be an expense, whatever it is and whether it is in the list or not, it is on topic: act on the listed entry '
            'they mean, or else reply "not_found". Repeat "off_topic" only if it is clearly no expense.')
TELLING = ("They seem to tell that they bought or paid for something, and not to ask how much they spent. A total is no "
           'answer to that. If they said no amount, the status is "ask": ask how much it was. If they did ask about '
           "their spending, repeat your reply.")
OFF_TOPIC = Understood([], None, None, off_topic=True)
NOT_FOUND = Understood([], None, None, not_found=True)


def _name(value) -> str | None:
    """A cleaned item name, or None when empty or only a field name."""
    name = " ".join(str(value or "").split())[:MAX_ITEM]
    return None if name.casefold() in FIELD_NAMES or not name else name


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
    try:
        checked = validate(cleaned, {e.id for e in entries}, customs, today)
    except InvalidAction as error:
        if str(error) != "unknown entry":
            raise
        raise InvalidAction('unknown entry; the status is "not_found" for an expense not in the list') from error
    return [_adjust(action, entries, learned) for action in checked]


def _parse(reply: str, speech: Speech, customs: list[str], learned: dict[str, str]) -> Understood:
    data = json.loads(reply)
    if not isinstance(data, dict) or data.get("status") not in ("done", "ask", "off_topic", "not_found"):
        raise InvalidAction("status")
    if data["status"] == "ask":
        return Understood([], clean_question(data.get("question"), speech), None)
    if data["status"] == "off_topic":
        if data.get("actions") or data.get("lookup"):
            raise InvalidAction("off_topic, but with something to do; leave out only the part that is off topic")
        return OFF_TOPIC
    if data["status"] == "not_found":
        if data.get("actions") or data.get("lookup"):
            raise InvalidAction("not_found, but with something to do; ask which expense they want to correct")
        return NOT_FOUND
    actions = _actions(data.get("actions"), speech.entries, customs, learned, speech.today)
    lookup = _lookup(data.get("lookup"), customs, speech.today)
    if not actions and lookup is None:
        raise InvalidAction('done with nothing to do; the status is "off_topic" if it is not about their expenses, '
                            'and "not_found" to change or remove an expense that is not in the list')
    return Understood(actions, None, lookup)


def _correction(reply: str, reason: Exception) -> list[dict]:
    return [{"role": "assistant", "content": reply},
            {"role": "user", "content": f"That reply was rejected ({reason}). Reply again, following the rules."}]


class _Model:
    """Asks the models, with one time limit and one number of chat calls shared by all that a sentence needs."""

    def __init__(self, sarvam):
        self.sarvam, self.calls_left = sarvam, MAX_CALLS
        self.main_failed = self.decided = self.answered = self.check_down = False
        self.checked_for = 0.0
        self.deadline = time.monotonic() + DEADLINE_SECONDS

    def _time_left(self, needed: float = 0) -> float:
        left = self.deadline - time.monotonic()
        if left <= needed:
            raise SarvamUnavailable("out of time")
        return left

    def _call(self, messages: list[dict], schema: dict, model: str, seconds: float) -> str:
        if not self.calls_left:
            raise NotUnderstood("too many calls")
        reply = self.sarvam.ask(messages, schema, min(self._time_left(), seconds), model)
        # A request that failed does not count.
        self.calls_left -= 1
        return reply

    def ask(self, messages: list[dict], schema: dict = SCHEMA) -> str:
        if not self.main_failed:
            try:
                return self._call(messages, schema, MAIN_MODEL, MAIN_SECONDS)
            except CallsUsedUp:
                raise
            except SarvamUnavailable:
                self.main_failed = True
                if self.deadline - time.monotonic() < BACKUP_NEEDS:
                    raise
        return self._call(messages, schema, BACKUP_MODEL, BACKUP_SECONDS)

    def decide(self, state: dict, questions: dict[str, str]) -> dict[str, float]:
        """The chances, or none when nothing is asked or the check is down."""
        if not questions or self.check_down or self.checked_for > CHECKING_SECONDS:
            return {}
        self.decided = True
        try:
            left = self._time_left(DECIDE_SECONDS)
            chances = self.sarvam.decide(state, questions)
        except SarvamUnavailable:
            self.check_down = True
            return {}
        self.answered = True
        self.checked_for += left - (self.deadline - time.monotonic())
        return chances


def _valid_reply(model: _Model, messages: list[dict], parse, schema: dict = SCHEMA) -> tuple[Understood, list[dict]]:
    """The first usable reply, and the conversation including it."""
    for _ in range(ATTEMPTS):
        reply = model.ask(messages, schema)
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

    def parse(reply: str) -> Understood:
        data = json.loads(reply)
        return Understood([], clean_question(data.get("question") if isinstance(data, dict) else None, speech), None)

    return _valid_reply(model, [*messages, {"role": "user", "content": order}], parse, QUESTION_SCHEMA)[0]


def _message(speech: Speech) -> dict:
    """What the check sees of a sentence. Any reply is left out, so that it does not sway the answer."""
    return {**({"earlier": speech.talk} if speech.talk else {}), "message": speech.text}


def _found(model: _Model, actions: list[Action], speech: Speech) -> list[Target]:
    """The entries to change or delete, with the names the person gave them."""
    found = targets(actions, speech)
    asked = places_asked(found, speech)
    return placed(found, model.decide(NAMES_ONLY, asked), speech) if asked else found


def _wrong_entry(model: _Model, messages: list[dict], actions: list[Action], found: list[Target],
                 speech: Speech) -> Understood | None:
    """What to say instead when an entry may not be the one meant, or nothing."""
    if not found:
        return None
    # The names are compared alone, because a sentence that holds a listed name sways the answer.
    known = names_known(found, model.decide(NAMES_ONLY, names_asked(found, speech)), speech)
    about = read_about(found, model.decide(_message(speech), message_asked(found, known, speech)), speech,
                       down=not model.answered)
    if not_listed(actions, found, known, about, speech):
        return NOT_FOUND
    unclear = unsettled(found, known, about, speech)
    return _ask_which(model, messages, unclear, speech) if unclear else None


def _ask_which(model: _Model, messages: list[dict], reason: str, speech: Speech) -> Understood:
    return replace(_ask_user(model, messages, reason, speech), which_entry=True)


def _may_be_listed(model: _Model, speech: Speech) -> bool:
    """Whether the message may name an entry, in any script, so that nobody may be told that it is not there."""
    said = overlap(speech)
    if said.said:
        questions = said.questions
        chances = model.decide(NAMES_ONLY, questions)
        if said.is_said(chances) or questions.keys() - chances.keys():
            return True
    questions = listed_questions(unseen(speech))
    return bool(questions) and model.decide(_message(speech), questions).get("listed", 1) > NOT_LISTED


def _missed(model: _Model, first: Understood, found: list[Target], listed: bool, speech: Speech) -> str:
    """What the model should look at again before its first reply is used at all, or nothing."""
    if first.not_found:
        doubt = not_found_doubt(speech, listed)
        return doubt and f"Check before they are told that it is not there. {doubt}"
    if first.off_topic:
        return ALTERING if model.decide(_message(speech), ALTERS).get("alters", 0) >= MAYBE_ALTERS else ""
    return names_doubt(found)


def _purchases_beyond(reply: str, actions: list[Action]) -> bool:
    """Whether there are more purchases now than in an earlier reply that saw something to change or remove."""
    try:
        data = json.loads(reply)
    except (ValueError, TypeError):
        # Nobody knows what it saw.
        return any(a.type == "add" for a in actions)
    try:
        kinds = [action.get("type") for action in data.get("actions") or []]
    except (TypeError, AttributeError):
        return False
    nothing_to_do = not kinds and not data.get("lookup")
    altering = data.get("status") == "not_found" or data.get("status") == "off_topic" and nothing_to_do
    return ((altering or bool({"change", "delete"} & set(kinds)))
            and sum(a.type == "add" for a in actions) > kinds.count("add"))


def _only_agreed(actions: list[Action], speech: Speech, correcting: bool) -> bool:
    """Whether a purchase comes from an answer without its price, or from one to a question about an entry.

    A new price as the answer to "how much?" is an ordinary purchase and costs no check."""
    prices = {a.amount_paise for a in actions if a.type == "add"}
    new = exact(spoken_numbers([speech.text])) - exact(spoken_numbers([turn["content"] for turn in speech.talk]))
    return bool(speech.talk and prices) and (correcting or not prices <= new)


def _not_bought(model: _Model, messages: list[dict], replies: list[str], actions: list[Action], speech: Speech,
                correcting: bool) -> Understood | None:
    """What to say instead when a correction or removal has become a purchase, or nothing."""
    if not (any(_purchases_beyond(reply, actions) for reply in replies) or _only_agreed(actions, speech, correcting)):
        return None
    asked = message_questions(unnamed=False, priced=True, talking=bool(speech.talk))
    chance = model.decide(_message(speech), asked).get("correction")
    if chance is not None and chance <= NOT_CORRECTION:
        return None
    if chance is not None and chance >= CLEARLY_CORRECTION and all(a.type == "add" for a in actions):
        if not _may_be_listed(model, speech):
            return NOT_FOUND
    reason = "It is not clear whether they tell of a new expense or want one that is written down changed or removed."
    return _ask_which(model, messages, reason, speech)


def _telling(model: _Model, result: Understood, speech: Speech) -> str:
    """A doubt about a lookup of one thing when they may only tell that they bought it."""
    lookup = result.lookup
    if result.actions or lookup is None or not (lookup.item or lookup.category):
        return ""
    return TELLING if model.decide(_message(speech), ASKS).get("asks", 1) <= NOT_ASKING else ""


def _checked(model: _Model, result: Understood, speech: Speech, off_topic: bool = False) -> Understood:
    """Holds back a question that is clearly not about an expense, or that is not clearly about one when the model
    first found the message off topic. Otherwise a sentence that was already checked is not checked again."""
    if result.question is None:
        return result
    # Not known, but only assumed while the check works, or no purchase could be told in two turns during an outage.
    if model.decided and not off_topic:
        return replace(result, correcting=model.answered)
    asked = {**_message(speech), "question": result.question}
    chances = model.decide(asked, {**ABOUT_EXPENSE, "correction": CORRECTION})
    if chances.get("about_expense", 0 if off_topic else 1) <= SURELY_NOT:
        return OFF_TOPIC
    return replace(result, correcting=chances.get("correction", 0) > NOT_CORRECTION)


def interpret(sarvam, text: str, language: str, entries: list[Entry], customs: list[str], learned: dict[str, str],
              talk: list[dict], today: date, correcting: bool = False) -> Understood:
    """correcting: the open question may be about a change or removal."""
    speech, model = Speech(text, talk, entries, today, language), _Model(sarvam)
    result = _checked(model, _understood(model, speech, customs, learned, correcting), speech)
    return replace(result, correcting=True) if correcting and result.question else result


def _second_look(model: _Model, messages: list[dict], parse, first: Understood, missed: str,
                 speech: Speech) -> tuple[Understood, list[dict]]:
    again, messages = _valid_reply(model, [*messages, {"role": "user", "content": missed}], parse)
    return _checked(model, again, speech, off_topic=True) if first.off_topic else again, messages


def _understood(model: _Model, speech: Speech, customs: list[str], learned: dict[str, str],
                correcting: bool) -> Understood:
    messages = [{"role": "system", "content": instructions(speech.language, speech.entries, customs, speech.today)},
                *speech.talk, {"role": "user", "content": speech.text}]
    parse = partial(_parse, speech=speech, customs=customs, learned=learned)
    start = len(messages)
    first, messages = _valid_reply(model, messages, parse)
    found = _found(model, first.actions, speech)
    listed = first.not_found and _may_be_listed(model, speech)
    missed = _missed(model, first, found, listed, speech)
    if missed:
        looked = first.not_found
        first, messages = _second_look(model, messages, parse, first, missed, speech)
        found = _found(model, first.actions, speech)
        listed = listed if looked else first.not_found and _may_be_listed(model, speech)
    if first.not_found:
        reason = "They seem to name an entry that is in the list. Ask which entry they mean."
        return _ask_which(model, messages, reason, speech) if listed else first
    replies = [message["content"] for message in messages[start:-1] if message["role"] == "assistant"]
    instead = (_not_bought(model, messages, replies, first.actions, speech, correcting)
               or _wrong_entry(model, messages, first.actions, found, speech))
    return instead or _saved_or_asked(model, messages, parse, first, speech)


def _saved_or_asked(model: _Model, messages: list[dict], parse, first: Understood, speech: Speech) -> Understood:
    """The reply itself, once its amounts, dates and lookup are ones the person can have meant."""
    doubt = "\n".join(filter(None, (doubts(first, speech), _telling(model, first, speech))))
    if not doubt:
        return first
    check = {"role": "user", "content": f"Check before this is saved. {doubt}"}
    second, messages = _valid_reply(model, [*messages, check], parse)
    if second.not_found and first.lookup and not first.actions:
        return first
    unsafe = "" if second.question else refusal(first.actions, second.actions, speech)
    return _ask_user(model, messages, unsafe, speech) if unsafe else second
