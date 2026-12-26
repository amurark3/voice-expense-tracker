"""Whether the entries to change or delete are the ones the person means."""
import json
from dataclasses import dataclass
from datetime import date

from app.checks import unused
from app.instructions import ELSE, NAMED, SAME, entry_questions, named_question
from app.names import closeness, find_name, only_corrects, same_words, says_more
from app.rules import Action
from app.speech import Speech, days_said, entry_line, exact, spoken_numbers
from app.store import Entry

# More questions than this are not sent, but asked about.
MAX_QUESTIONS = 40
NAME_IT = ('"said_item" is what the person called it, and null when they only point to an entry, such as "the last one". '
           'If what they mean is not in the list, the status is "not_found". If it is not clear, the status is "ask".')


@dataclass(frozen=True)
class Doubt:
    """What stands in the way of a reply. An empty one means that nothing does."""
    look: str = ""  # what the model should look at again, once
    ask: str = ""  # why only a question to the person will do, when it cannot look again


@dataclass(frozen=True)
class Target:
    """An entry to change or delete, with what the person called it, or nothing when they only pointed at it."""
    action: Action
    entry: Entry
    name: str
    heard: bool  # code finds the name in what was said


def _target(action: Action, speech: Speech) -> Target:
    entry = speech.entry(action)
    listed = find_name(entry.item, speech.whole)
    return Target(action, entry, action.said or listed and entry.item,
                  bool(listed or find_name(action.said, speech.whole)))


def targets(actions: list[Action], speech: Speech) -> list[Target]:
    return [_target(action, speech) for action in actions if action.type != "add"]


def _corrects_plainly(target: Target, speech: Speech) -> bool:
    """Whether they say only the entry's name, its amount and a new one, so that nothing else can be meant."""
    action, old = target.action, target.entry
    return (not speech.talk and action.amount_paise not in (None, old.amount_paise)
            and {action.amount_paise, old.amount_paise} <= exact(speech.numbers) and only_corrects(old.item, speech.text))


def questions(found: list[Target], speech: Speech) -> dict[str, str]:
    """What to ask about the entries, all in one request. Nothing for a listed name that was said and no more."""
    asked = {}
    for number, target in enumerate(found, 1):
        if target.name:
            same = same_words(target.name, target.entry.item)
            asked |= entry_questions(number, speech.whole, target.entry.item, None if same else target.name,
                                     says_more(target.entry.item, speech.whole) and not _corrects_plainly(target, speech))
    if not all(target.heard for target in found):
        asked |= named_question(speech.whole)
    return asked


def _fits_another(target: Target, speech: Speech) -> bool:
    """Whether the name is closer to that of another entry."""
    own = closeness(target.entry.item, target.name)
    return any(closeness(entry.item, target.name) > own for entry in speech.entries)


def _something_else(target: Target, about: str) -> Doubt:
    item = json.dumps(target.entry.item, ensure_ascii=False)
    return Doubt(f"Check before this is saved. {about} {item}. {NAME_IT}",
                 f"{about} {item}. Ask which entry they mean, or whether it is a new expense.")


def _target_doubt(number: int, target: Target, asked: dict[str, str], chances: dict[str, float], speech: Speech) -> Doubt:
    if target.name and _fits_another(target, speech):
        return _something_else(target, "The name they said is another entry's, and not")
    if any(key not in chances for key in (f"same_{number}", f"other_{number}", "named") if key in asked):
        return Doubt(ask="It is not clear which entry they mean. Ask which one.")
    other = chances.get(f"same_{number}", 1) < SAME or chances.get(f"other_{number}", 0) >= ELSE
    names_it = target.heard or chances["named"] >= NAMED
    # Whatever the message seems to name, a doubt about the name given comes first.
    if other or names_it and not target.name:
        return _something_else(target, "They seem to mean something other than the entry")
    if not names_it:
        return Doubt() if _pointed_at(target.action, target.entry, speech) else Doubt(
            ask="It is not clear which entry they mean. Ask which one.")
    if not _which_of_a_name(target.action, target.entry, speech):
        listed = "\n".join(map(entry_line, [target.entry, *_same_name(target.entry, speech.entries)]))
        return Doubt(ask=f"It is not clear that they mean one of these:\n{listed}\nAsk which one, by its day or amount.")
    return Doubt()


def entry_doubt(found: list[Target], asked: dict[str, str], chances: dict[str, float], speech: Speech) -> Doubt:
    """The first doubt about any of the entries."""
    doubts = (_target_doubt(number, target, asked, chances, speech) for number, target in enumerate(found, 1))
    return next((doubt for doubt in doubts if doubt != Doubt()), Doubt())


def new_or_not(found: list[Target], speech: Speech) -> str:
    """Why it is unclear whether a new amount is a purchase, unless the sentence is a correction."""
    entry = next((target.entry for target in found if _reprices(target.action, speech)), None)
    return entry and f"Ask whether this is a new expense or a correction of this entry:\n{entry_line(entry)}" or ""


def _same_name(entry: Entry, others: list[Entry]) -> list[Entry]:
    return [e for e in others if e.id != entry.id and e.item.casefold() == entry.item.casefold()]


def _reprices(action: Action, speech: Speech) -> bool:
    """A new amount given without the old one, which could also be a new purchase."""
    if action.type != "change" or action.amount_paise is None or speech.talk:
        return False
    return speech.entry(action).amount_paise not in {action.amount_paise, *exact(speech.numbers)}


def _picked(action: Action, old: Entry, rivals: list[Entry], texts: list[str], today: date) -> bool | None:
    """Whether the amount or day said picks this entry from its rivals, or None when neither tells."""
    amounts = exact(spoken_numbers(texts)) - {action.amount_paise}
    # A day said while moving an entry to another day may be the new one.
    days = days_said(texts, today) if action.day in (None, old.day) else set()
    if old.amount_paise in amounts and all(e.amount_paise != old.amount_paise for e in rivals):
        return True
    if days and old.day not in days:
        return False
    if days == {old.day} and all(e.day != old.day for e in rivals):
        return True
    return False if amounts & {e.amount_paise for e in rivals} - {old.amount_paise} else None


def _which_of_a_name(action: Action, old: Entry, speech: Speech) -> bool:
    rivals = _same_name(old, speech.entries)
    picked = _picked(action, old, rivals, speech.texts, speech.today)
    if picked is not None:
        return picked
    return (not rivals or old.amount_paise in exact(spoken_numbers([speech.question]))
            or old.day in days_said([speech.question], speech.today))


def _pointed_at(action: Action, old: Entry, speech: Speech) -> bool:
    """For a sentence that names nothing: whether what it does say, or our question, leads to this entry."""
    rivals = [e for e in speech.entries if e.id != old.id]
    picked = _picked(action, old, rivals, [speech.text], speech.today)
    if picked is not None:
        return picked
    if speech.talk:
        return bool(_picked(action, old, rivals, [speech.question], speech.today))
    latest = old.id == max(e.id for e in speech.entries)
    return latest and not days_said([speech.text], speech.today) and not unused([action], speech)


def listed_names(speech: Speech) -> list[str]:
    """The names of entries that code finds in the message."""
    return list(dict.fromkeys(e.item for e in speech.entries if find_name(e.item, speech.text)))
