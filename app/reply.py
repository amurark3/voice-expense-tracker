"""Read the structured reply, keeping proposed changes separate from the book."""
import json
from dataclasses import dataclass, replace
from datetime import date

from app.goal_request import GoalRequest, read_goal, without_wishes
from app.income_talk import IncomeStep, income_proposal
from app.pot_talk import PotStep, proposal
from app.questions import clean_question
from app.rules import CATEGORIES, MAX_ITEM, OTHER, Action, InvalidAction, own_category, validate
from app.speech import Speech
from app.store import Entry
from app.wording import plain

FIELD_NAMES = {"amount", "item", "category", "date"}
NO_CATEGORY = {"all", "everything", "none", "null"}


@dataclass(frozen=True)
class Lookup:
    start: date
    end: date
    category: str | None
    item: str | None
    guessed: bool = False  # the item was given as a category, and there is none of that name


@dataclass(frozen=True)
class Understood:
    actions: list[Action]
    question: str | None
    lookup: Lookup | None
    off_topic: bool = False
    not_found: bool = False
    which_entry: bool = False  # the question is about which entry to change or remove
    goal: GoalRequest | None = None
    correcting: bool = False  # the question may be about a change or removal, so its answer may buy nothing unchecked
    doubted: frozenset[int] = frozenset()  # the question is whether these prices, said in words, are right
    proposal: str = ""
    income: IncomeStep | None = None
    pot: PotStep | None = None
    chat: bool = False
    goal_alone: bool = False  # no other use for a number, even before we drop purchases that were only wishes


OFF_TOPIC = Understood([], None, None, off_topic=True)
NOT_FOUND = Understood([], None, None, not_found=True)


def _name(value) -> str | None:
    """A cleaned item name, or None when empty or only a field name."""
    name = " ".join(str(value or "").split())[:MAX_ITEM]
    return None if name.casefold() in FIELD_NAMES or not name else name


def _category_asked(value, customs: list[str], shown: dict[str, str]) -> tuple[str | None, str | None]:
    """The category that was asked about, or else its name, which may be that of an item."""
    name = " ".join(str(value or "").split())
    key = name.casefold().replace(" ", "_")
    category = key if key in CATEGORIES else own_category(name, customs, shown)
    return category, None if category or key in NO_CATEGORY else _name(name)


def _lookup(raw, customs: list[str], shown: dict[str, str], today: date) -> Lookup | None:
    if raw is None:
        return None
    try:
        start = date.fromisoformat(raw["start"])
        end = min(date.fromisoformat(raw["end"]), today)
    except (KeyError, TypeError, ValueError) as error:
        raise InvalidAction("lookup date") from error
    if start > end:
        raise InvalidAction("lookup range")
    category, unknown = _category_asked(raw.get("category"), customs, shown)
    item = _name(raw.get("item"))
    # An unknown category must not turn the answer into the total of everything.
    return Lookup(start, end, category, item or unknown, guessed=item is None and unknown is not None)


def _adjust_add(action: Action, learned: dict[str, str]) -> Action:
    remembered = learned.get(action.item.casefold())
    if remembered and (not action.by_user or action.category == OTHER):
        return replace(action, category=remembered, by_user=False)
    return action


def _adjust_change(action: Action, old: Entry, learned: dict[str, str], shown: dict[str, str]) -> Action:
    """The category moves only when the person named one or the item is now different."""
    # What the page or the person calls an entry now is no new name for it.
    called = {plain(name) for name in (action.said, shown.get(old.item, "")) if name} - {plain(old.item)}
    if action.item is not None and plain(action.item) in called:
        action = replace(action, item=None)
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


def _adjust(action: Action, entries: list[Entry], learned: dict[str, str], shown: dict[str, str]) -> Action:
    if action.type == "add":
        return _adjust_add(action, learned)
    if action.type == "change":
        return _adjust_change(action, next(e for e in entries if e.id == action.entry_id), learned, shown)
    return action


def _actions(raw, speech: Speech, customs: list[str], learned: dict[str, str]) -> list[Action]:
    if not isinstance(raw, list) or not all(isinstance(a, dict) for a in raw):
        raise InvalidAction("actions")
    cleaned = [{**a, "item": _name(a.get("item"))} for a in raw]
    try:
        checked = validate(cleaned, {e.id for e in speech.entries}, customs, speech.today, speech.shown)
    except InvalidAction as error:
        if str(error) != "unknown entry":
            raise
        raise InvalidAction('unknown entry; the status is "not_found" for an expense not in the list') from error
    return [_adjust(action, speech.entries, learned, speech.shown) for action in checked]


def parse(reply: str, speech: Speech, customs: list[str], learned: dict[str, str], pots, decide, initial, pending) -> Understood:
    data = json.loads(reply)
    if not isinstance(data, dict) or data.get("status") not in ("done", "ask", "chat", "off_topic", "not_found"):
        raise InvalidAction("status")
    if data["status"] == "chat":
        return Understood([], None, None, chat=True)
    income = income_proposal(data, speech, pots, decide, initial)
    if income:
        return Understood([], income.question, None, income=income)
    step = proposal(data, speech, pots, decide, initial, pending)
    if step:
        return Understood([], step.question, None, pot=step)
    goal = read_goal(data.get("goal"), customs, speech.shown)
    if goal and not data.get("actions") and not data.get("lookup"):
        # Its missing amounts are asked for by code, whatever status or question the model gave.
        return Understood([], None, None, goal=goal, goal_alone=True)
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
    actions = without_wishes(_actions(data.get("actions"), speech, customs, learned), goal, speech.text)
    lookup = _lookup(data.get("lookup"), customs, speech.shown, speech.today)
    if not actions and lookup is None and goal is None:
        raise InvalidAction('done with nothing to do; the status is "off_topic" if it is not about their expenses, '
                            'and "not_found" to change or remove an expense that is not in the list')
    return Understood(actions, None, lookup, goal=goal)
