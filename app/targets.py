"""Which entry the person means when they change or delete one."""
import json
from dataclasses import dataclass
from datetime import date

from app.checks import unused
from app.instructions import SURE, SURELY_NOT
from app.rules import Action
from app.speech import Speech, days_said, entry_line, exact, named, spoken_numbers
from app.store import Entry


@dataclass(frozen=True)
class About:
    """What a fresh look at the sentence is sure of."""
    # Entry names, in casefold.
    same: frozenset[str] = frozenset()
    different: frozenset[str] = frozenset()
    nameless: bool = False
    correction: bool = False


def read_about(chances: dict[str, float], names: list[str]) -> About:
    sure = {key for key, chance in chances.items() if chance >= SURE}
    likely = {name.casefold(): chances.get(f"same_{number}") for number, name in enumerate(names, 1)}
    same = frozenset(name for name, chance in likely.items() if chance is not None and chance >= SURE)
    different = frozenset(name for name, chance in likely.items() if chance is not None and chance <= SURELY_NOT)
    return About(same, different, "nameless" in sure, "correction" in sure)


def _same_name(entry: Entry, others: list[Entry]) -> list[Entry]:
    return [e for e in others if e.id != entry.id and e.item.casefold() == entry.item.casefold()]


def _changing(actions: list[Action]) -> list[Action]:
    return [a for a in actions if a.type != "add"]


def changed_names(actions: list[Action], speech: Speech) -> list[str]:
    """Names of the entries being changed or deleted, each once."""
    return list({e.item.casefold(): e.item for e in map(speech.entry, _changing(actions))}.values())


def any_unnamed(actions: list[Action], speech: Speech) -> bool:
    """Whether the sentence leaves out the name of an entry being changed or deleted."""
    return not all(named(speech.entry(a), speech.text) for a in _changing(actions))


def reprices(action: Action, speech: Speech) -> bool:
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
        asked = _picked(action, old, rivals, [speech.question], speech.today)
        return bool(asked) or named(old, speech.question) and not _same_name(old, rivals)
    latest = old.id == max(e.id for e in speech.entries)
    return latest and not days_said([speech.text], speech.today) and not unused([action], speech)


def _doubt(action: Action, about: About, speech: Speech) -> str:
    old, name = speech.entry(action), speech.entry(action).item.casefold()
    literal = named(old, speech.text)
    if name in about.same or literal and name not in about.different:
        if not _which_of_a_name(action, old, speech):
            listed = "\n".join(map(entry_line, [old, *_same_name(old, speech.entries)]))
            return f"It is not clear that they mean one of these:\n{listed}\nAsk which one, by its day or amount."
    elif literal or not about.nameless:
        return (f"It is not clear that they mean the entry {json.dumps(old.item, ensure_ascii=False)}. "
                "Ask which entry they mean, or whether it is a new expense.")
    elif not _pointed_at(action, old, speech):
        return "It is not clear which entry they mean. Ask which one."
    if not about.correction and reprices(action, speech):
        return f"Ask whether this is a new expense or a correction of this entry:\n{entry_line(old)}"
    return ""


def unsettled(actions: list[Action], about: About, speech: Speech) -> str:
    """Why it is unclear which entry is meant, or nothing."""
    return next(filter(None, (_doubt(a, about, speech) for a in _changing(actions))), "")
