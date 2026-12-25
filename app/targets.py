"""Which entry the person means when they change or delete one."""
import json
from dataclasses import dataclass, replace
from datetime import date

from app.checks import unused
from app.rules import Action
from app.speech import Speech, days_said, entry_line, exact, named, spoken_numbers, tokens
from app.store import Entry


@dataclass(frozen=True)
class About:
    """What a fresh look at the sentence says it is about."""
    thing: str | None  # None when it names nothing
    same: frozenset[str] = frozenset()  # entry names it matches, in casefold
    correction: bool = False


UNKNOWN = About("something else")


def read_about(reply: str, names: list[str]) -> About:
    try:
        answer = json.loads(reply)
        thing, correction = answer["thing"], answer["correction"] is True
        same = frozenset(name.casefold() for number, name in enumerate(names, 1) if answer[f"same_{number}"] is True)
    except (ValueError, TypeError, KeyError):
        return UNKNOWN
    if thing is None or isinstance(thing, str) and thing.strip().casefold() in ("", "null", "none"):
        return About(None, same, correction)
    return About(thing, same, correction) if isinstance(thing, str) else UNKNOWN


def _same_name(entry: Entry, others: list[Entry]) -> list[Entry]:
    return [e for e in others if e.id != entry.id and e.item.casefold() == entry.item.casefold()]


def _changing(actions: list[Action]) -> list[Action]:
    return [a for a in actions if a.type != "add"]


def unnamed(actions: list[Action], speech: Speech) -> list[str]:
    """Names of the entries being changed or deleted that the sentence does not say literally."""
    entries = [speech.entry(a) for a in _changing(actions)]
    return list({e.item.casefold(): e.item for e in entries if not named(e, speech.text)}.values())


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
    old = speech.entry(action)
    if named(old, speech.text) or old.item.casefold() in about.same:
        if not _which_of_a_name(action, old, speech):
            listed = "\n".join(map(entry_line, [old, *_same_name(old, speech.entries)]))
            return f"It is not clear that they mean one of these:\n{listed}\nAsk which one, by its day or amount."
    elif about.thing:
        return (f"They spoke of {json.dumps(about.thing, ensure_ascii=False)}, which is not the entry "
                f"{json.dumps(old.item, ensure_ascii=False)}. Ask which entry they mean, or whether "
                "it is a new expense.")
    elif not _pointed_at(action, old, speech):
        return "It is not clear which entry they mean. Ask which one."
    if not about.correction and reprices(action, speech):
        return f"Ask whether this is a new expense or a correction of this entry:\n{entry_line(old)}"
    return ""


def unsettled(actions: list[Action], about: About, speech: Speech) -> str:
    """Why it is unclear which entry is meant, or nothing."""
    known = tokens([speech.entry(a).item for a in _changing(actions)])
    if about.thing and tokens([about.thing]) & tokens([speech.text]) - known:
        # The sentence itself names something else, whatever the model says about it being the same.
        about = replace(about, same=frozenset())
    return next(filter(None, (_doubt(a, about, speech) for a in _changing(actions))), "")
