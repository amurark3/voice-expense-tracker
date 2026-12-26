"""Which entry the person means when they change or delete one."""
import json
from dataclasses import dataclass
from datetime import date

from app.checks import unused
from app.instructions import CLEARLY_SAME, SURE, SURELY_NOT, about_questions
from app.rules import Action
from app.speech import Speech, days_said, entry_line, exact, named, spoken_numbers, words_around
from app.store import Entry


@dataclass(frozen=True)
class About:
    """What a fresh look at the sentence is sure of."""
    # Entry names, in casefold.
    same: frozenset[str] = frozenset()
    different: frozenset[str] = frozenset()
    whole: frozenset[str] = frozenset()  # said by itself, not as part of a longer name
    nameless: bool = False
    correction: bool = False
    nothing_else: bool = False  # it names something, and none of the other entries


def read_about(chances: dict[str, float], actions: list[Action], speech: Speech) -> About:
    names = [e.item for e in _changed(actions, speech)]

    def those(key: str, fits) -> frozenset[str]:
        return frozenset(name.casefold() for number, name in enumerate(names, 1)
                         if f"{key}_{number}" in chances and fits(chances[f"{key}_{number}"]))

    def no(chance: float) -> bool:
        return chance <= SURELY_NOT

    def yes(chance: float) -> bool:
        return chance >= SURE

    return About(
        same=those("same", lambda chance: chance >= CLEARLY_SAME),
        different=those("same", no) | those("longer", yes), whole=those("longer", no),
        nameless=yes(chances.get("nameless", 0)), correction=yes(chances.get("correction", 0)),
        nothing_else=no(chances.get("nameless", 0)) and no(chances.get("other", 0)))


def _same_name(entry: Entry, others: list[Entry]) -> list[Entry]:
    return [e for e in others if e.id != entry.id and e.item.casefold() == entry.item.casefold()]


def _changing(actions: list[Action]) -> list[Action]:
    return [a for a in actions if a.type != "add"]


def _changed(actions: list[Action], speech: Speech) -> list[Entry]:
    """The entries being changed or deleted, each name once."""
    return list({e.item.casefold(): e for e in map(speech.entry, _changing(actions))}.values())


def questions_about(actions: list[Action], speech: Speech) -> dict[str, str]:
    """What to ask about the sentence before an entry is changed or deleted, or nothing."""
    changed = _changed(actions, speech)
    if not changed:
        return {}
    known = {e.item.casefold() for e in changed}
    others = {e.item.casefold(): e.item for e in speech.entries if e.item.casefold() not in known}
    return about_questions(
        {e.item: words_around(e, speech.text) for e in changed}, list(others.values()),
        unnamed=not all(named(e, speech.text) for e in changed),
        priced=any(a.amount_paise is not None for a in _changing(actions)), talking=bool(speech.talk))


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


def _is_meant(old: Entry, about: About, speech: Speech) -> bool:
    """Whether the sentence names this entry. Its name inside a longer one is not enough."""
    name = old.item.casefold()
    if not named(old, speech.text):
        return name in about.same
    return name not in about.different and (name in about.whole or not words_around(old, speech.text))


def _doubt(action: Action, about: About, speech: Speech) -> str:
    old = speech.entry(action)
    literal = named(old, speech.text)
    if _is_meant(old, about, speech):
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


def not_listed(actions: list[Action], about: About, speech: Speech) -> bool:
    """Whether all they want changed or removed is clearly something that is not among the entries."""
    def is_other(action: Action) -> bool:
        if action.type == "add" or action.amount_paise is not None and not about.correction:
            return False
        return speech.entry(action).item.casefold() in about.different - about.same

    return bool(actions) and about.nothing_else and all(map(is_other, actions))
