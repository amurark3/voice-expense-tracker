"""Whether the entries to change or delete are the ones the person means."""
import json
from dataclasses import dataclass
from datetime import date

from app.checks import unused
from app.instructions import (
    CLEARLY_CORRECTION, CLEARLY_NAMELESS, CLEARLY_SAME, MAYBE_NAMING, MAYBE_OTHER, NO_OTHER, NOT_NAMING, NOT_SAME,
    message_questions)
from app.rules import Action
from app.speech import Speech, days_said, entry_line, exact, named, spoken_numbers
from app.store import Entry
from app.targets import Target, is_longer, listed_beside, names_another, too_many


@dataclass(frozen=True)
class Known:
    """What the names alone say about one target."""
    meant: bool | None  # True when its entry is meant, False when another thing is, None when unsure
    other: float = 0  # how likely the name is another entry's
    no_thing: bool = False  # the name given is only a word such as "entry"
    longer: bool = False  # the name may be a part of another thing's name


@dataclass(frozen=True)
class About:
    """What a fresh look at the sentence is sure of."""
    nameless: bool  # it names nothing and only points at an entry
    naming: bool  # it may name something
    clearly_nameless: bool  # both answers are clear, so that even a name the model gave is none
    names_a_thing: bool  # it does name something, so that this may be missing from the list
    correction: bool


def _meant(number: int, target: Target, chances: dict[str, float], longer: bool, speech: Speech) -> bool | None:
    if not target.said or names_another(target, speech):
        return None
    same = 1 if target.is_listed_name else chances.get(f"same_{number}")
    if same is None or NOT_SAME < same < CLEARLY_SAME:
        return None
    if same <= NOT_SAME:
        # The entry's own name was said too, so nothing is clear.
        return None if target.claimed else False
    return None if longer else True


def names_known(found: list[Target], chances: dict[str, float], speech: Speech) -> list[Known]:
    """Without a chance, because the check is down, only a listed name that stands alone is meant."""
    many, known = too_many(found), []
    for number, target in enumerate(found, 1):
        longer = many or is_longer(number, target, chances) or names_another(target, speech)
        known.append(Known(_meant(number, target, chances, longer, speech), chances.get(f"other_{number}", 0),
                           chances.get(f"thing_{number}", 1) <= NOT_NAMING, longer))
    return known


def message_asked(found: list[Target], known: list[Known], speech: Speech) -> dict[str, str]:
    """What to ask about the sentence itself, or nothing when the names have settled it."""
    if any(target.unfounded for target in found) or any(k.meant is None and t.said for t, k in zip(found, known)):
        return {}
    # What the model took for a name may be a word such as "entry", so a missing thing needs this too.
    unnamed = any(target.earlier or not target.said or k.meant is False for target, k in zip(found, known))
    priced = any(reprices(target.action, speech) or k.meant is False and target.action.amount_paise is not None
                 for target, k in zip(found, known))
    return message_questions(unnamed=unnamed, priced=priced, talking=bool(speech.talk))


def _only_one_asked_about(entry: Entry, speech: Speech) -> bool:
    asked = {e.item.casefold() for e in speech.entries if named(e, speech.question)}
    return asked == {entry.item.casefold()}


def read_about(found: list[Target], message: dict[str, float], speech: Speech, down: bool) -> About:
    """While the check is down, and has answered nothing at all, a reply may still agree to our question about one entry."""
    agreed = down and not message and all(_only_one_asked_about(target.entry, speech) for target in found)
    naming, nameless = message.get("naming", 0 if agreed else 1), message.get("nameless", int(agreed))
    return About(nameless=naming < MAYBE_NAMING and nameless >= CLEARLY_NAMELESS, naming=naming >= MAYBE_NAMING,
                 clearly_nameless=bool(message) and naming <= NOT_NAMING and nameless >= CLEARLY_NAMELESS,
                 names_a_thing=bool(message) and naming >= MAYBE_NAMING and nameless < CLEARLY_NAMELESS,
                 correction=message.get("correction", 0) >= CLEARLY_CORRECTION)


def _same_name(entry: Entry, others: list[Entry]) -> list[Entry]:
    return [e for e in others if e.id != entry.id and e.item.casefold() == entry.item.casefold()]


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


def _is_latest(old: Entry, action: Action, speech: Speech) -> bool:
    latest = old.id == max(e.id for e in speech.entries)
    return latest and not days_said([speech.text], speech.today) and not unused([action], speech)


def _pointed_at(target: Target, known: Known, speech: Speech) -> bool:
    """For a sentence that names nothing: whether what it does say, or our question, leads to this entry."""
    action, old = target.action, target.entry
    rivals = [e for e in speech.entries if e.id != old.id]
    picked = _picked(action, old, rivals, [speech.text], speech.today)
    if picked is not None:
        return picked
    if speech.talk:
        asked = _picked(action, old, rivals, [speech.question], speech.today)
        return bool(asked) or bool(target.asked) and not known.longer and not _same_name(old, rivals)
    return _is_latest(old, action, speech)


def _fits_two(target: Target, known: Known, speech: Speech) -> bool:
    """Whether the name is as good for another entry, and no amount or day picks this one."""
    rivals = [e for e in speech.entries if e.id != target.entry.id]
    return known.other >= MAYBE_OTHER and not _picked(
        target.action, target.entry, rivals, speech.texts, speech.today)


def _only_points(target: Target, known: Known, about: About, speech: Speech) -> bool:
    """Whether the name given is only a word such as "the last entry", for the latest one."""
    return (known.meant is False and known.no_thing and known.other <= NO_OTHER and about.clearly_nameless
            and not speech.talk and _is_latest(target.entry, target.action, speech))


def _unclear_entry(target: Target, known: Known, about: About, speech: Speech, alone: bool) -> str:
    action, old = target.action, target.entry
    if known.meant and not (target.earlier and about.naming):
        if _fits_two(target, known, speech):
            return "What they named could be more than one of the entries. Ask which one, by its day or amount."
        if not _which_of_a_name(action, old, speech):
            listed = "\n".join(map(entry_line, [old, *_same_name(old, speech.entries)]))
            return f"It is not clear that they mean one of these:\n{listed}\nAsk which one, by its day or amount."
        return ""
    if alone and _only_points(target, known, about, speech):
        return ""
    # A name that may be part of a longer one is no pointer, not even with an amount that fits.
    if target.unfounded or target.said and (not target.earlier or known.longer) or not about.nameless:
        return (f"It is not clear that they mean the entry {json.dumps(old.item, ensure_ascii=False)}. "
                "Ask which entry they mean, or whether it is a new expense.")
    return "" if _pointed_at(target, known, speech) else "It is not clear which entry they mean. Ask which one."


def unsettled(found: list[Target], known: list[Known], about: About, speech: Speech) -> str:
    """Why it is unclear which entry is meant, or nothing."""
    for target, one in zip(found, known):
        unclear = _unclear_entry(target, one, about, speech, alone=len(found) == 1)
        if unclear:
            return unclear
        if not about.correction and reprices(target.action, speech):
            return f"Ask whether this is a new expense or a correction of this entry:\n{entry_line(target.entry)}"
    return ""


def not_listed(actions: list[Action], found: list[Target], known: list[Known], about: About, speech: Speech) -> bool:
    """Whether all they want changed or removed is clearly something that is not among the entries."""
    # Picking every one of several entries is about "everything", not about one missing thing.
    everything = 1 < len(speech.entries) == len({a.entry_id for a in actions})
    missing = all(one.meant is False and one.other <= NO_OTHER and not target.earlier
                  and (target.action.amount_paise is None or about.correction) for target, one in zip(found, known))
    return (bool(actions) and len(found) == len(actions) and missing and about.names_a_thing and not everything
            and not listed_beside(found, speech))
