"""Which entry the person means when they change or delete one."""
import json
from dataclasses import dataclass
from datetime import date

from app.checks import unused
from app.instructions import (
    CLEARLY_CORRECTION, CLEARLY_LONGER, CLEARLY_NAMELESS, CLEARLY_SAME, NO_OTHER, NOT_LONGER, NOT_NAMELESS,
    SAID_NOT_SAME, UNSAID_NOT_SAME, about_questions)
from app.rules import Action
from app.speech import Speech, days_said, entry_line, exact, named, spoken_numbers, words_around
from app.store import Entry


@dataclass(frozen=True)
class About:
    """What a fresh look at the sentence is sure of."""
    # For each entry name, in casefold: True when it is meant, False when another thing is, None when unsure.
    meant: dict[str, bool | None]
    nameless: bool  # it names nothing and only points at an entry
    correction: bool
    nothing_else: bool  # it names something, and none of the entries left alone


def _said_name_meant(same: float | None, longer: float | None, words: str) -> bool | None:
    """For a name that was said. Only a longer name makes it another thing, never a low chance of being the same."""
    if words and (longer is None or longer > NOT_LONGER):
        disagree = same is None or same >= CLEARLY_SAME
        return False if longer is not None and longer >= CLEARLY_LONGER and not disagree else None
    return None if same is not None and same <= SAID_NOT_SAME else True


def _unsaid_name_meant(same: float | None) -> bool | None:
    if same is None or UNSAID_NOT_SAME < same < CLEARLY_SAME:
        return None
    return same >= CLEARLY_SAME


def _only_one_asked_about(entry: Entry, speech: Speech) -> bool:
    asked = {e.item.casefold() for e in speech.entries if named(e, speech.question)}
    return asked == {entry.item.casefold()}


def read_about(chances: dict[str, float], actions: list[Action], speech: Speech) -> About:
    """Without any chances, because the check is down, a reply may still agree to our question about one entry."""
    changed = _changed(actions, speech)
    meant = {}
    for number, entry in enumerate(changed, 1):
        same, longer = chances.get(f"same_{number}"), chances.get(f"longer_{number}")
        said = named(entry, speech.text)
        meant[entry.item.casefold()] = (_said_name_meant(same, longer, words_around(entry, speech.text)) if said
                                        else _unsaid_name_meant(same))
    nameless, other = chances.get("nameless", 0), chances.get("other", 0)
    agreed = not chances and all(_only_one_asked_about(entry, speech) for entry in changed)
    return About(meant, nameless >= CLEARLY_NAMELESS or agreed, chances.get("correction", 0) >= CLEARLY_CORRECTION,
                 nameless <= NOT_NAMELESS and other <= NO_OTHER)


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


def _doubt(action: Action, about: About, speech: Speech) -> str:
    old = speech.entry(action)
    if about.meant[old.item.casefold()]:
        if not _which_of_a_name(action, old, speech):
            listed = "\n".join(map(entry_line, [old, *_same_name(old, speech.entries)]))
            return f"It is not clear that they mean one of these:\n{listed}\nAsk which one, by its day or amount."
    elif named(old, speech.text) or not about.nameless:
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
        return about.meant[speech.entry(action).item.casefold()] is False

    # Picking every one of several entries is about "everything", not about one missing thing.
    everything = 1 < len(speech.entries) == len({a.entry_id for a in actions})
    return bool(actions) and about.nothing_else and not everything and all(map(is_other, actions))
