"""Which entry the person means when they change or delete one."""
import json
from dataclasses import dataclass, replace
from datetime import date

from app.checks import unused
from app.instructions import (
    CLEARLY_CORRECTION, CLEARLY_NAMELESS, CLEARLY_SAME, MAYBE_LONGER, MAYBE_NAMING, NO_OTHER, NOT_SAME,
    message_questions, name_questions)
from app.names import NEARBY, find_name, phrases
from app.rules import Action
from app.speech import Speech, days_said, entry_line, exact, in_order, named, spoken_numbers
from app.store import Entry


@dataclass(frozen=True)
class Target:
    """An entry to change or delete, with the name the person gave, in the words they spoke."""
    action: Action
    entry: Entry
    said: str = ""
    earlier: bool = False  # the name is not in the latest message but in one before it
    unfounded: bool = False  # the model gave a name nobody said, or none although the entry's name was said
    longer: tuple[str, ...] = ()  # the name with the words beside it, which could make it another thing

    @property
    def is_listed_name(self) -> bool:
        return in_order(self.said) == in_order(self.entry.item)


@dataclass(frozen=True)
class About:
    """What a fresh look at the names and the sentence is sure of."""
    # For each target: True when its entry is meant, False when another thing is, None when unsure.
    meant: tuple[bool | None, ...]
    not_others: bool  # none of the names is one of the other entries
    nameless: bool  # the sentence names nothing and only points at an entry
    naming: bool  # the sentence may name something
    names_a_thing: bool  # it does name something, so that this may be missing from the list
    correction: bool


def _same_name(entry: Entry, others: list[Entry]) -> list[Entry]:
    return [e for e in others if e.id != entry.id and e.item.casefold() == entry.item.casefold()]


def _spoken(action: Action, entry: Entry, text: str) -> str:
    """What they called it in this text. The entry's whole name, if that was said, beats a part of it."""
    said = find_name(action.said, text)
    whole = find_name(entry.item, text)
    return whole if said and whole == " ".join(in_order(entry.item)) and find_name(said, whole) else said


def _target(action: Action, speech: Speech) -> Target:
    entry = speech.entry(action)
    said = _spoken(action, entry, speech.text)
    if said:
        return Target(action, entry, said, longer=tuple(phrases(said, speech.text)))
    if named(entry, speech.text):
        return Target(action, entry, unfounded=True)
    before = next(filter(None, (_spoken(action, entry, text) for text in reversed(speech.texts[:-1]))), "")
    # A name that only our own question has was not given by the person, who may still agree to it.
    invented = bool(action.said) and not before and not find_name(action.said, speech.question)
    return Target(action, entry, before, earlier=bool(before), unfounded=invented)


def _apart(target: Target, found: list[Target]) -> Target:
    """Without the phrases that reach the next thing they want changed, as "tea and milk" does from "tea"."""
    starts = {in_order(other.said)[0] for other in found if other.said and other.said != target.said}
    reaching = len(in_order(target.said)) + NEARBY
    kept = (phrase for phrase in target.longer
            if len(in_order(phrase)) < reaching or in_order(phrase)[-1] not in starts)
    return replace(target, longer=tuple(kept))


def targets(actions: list[Action], speech: Speech) -> list[Target]:
    found = [_target(action, speech) for action in actions if action.type != "add"]
    return [_apart(target, found) for target in found]


def names_doubt(found: list[Target]) -> str:
    """What to check again when a name was not copied from what was said."""
    if not any(target.unfounded for target in found):
        return ""
    return ('Every "said_item" must be copied letter for letter from what the person said, in their script and in full, '
            "and it is null only when they name nothing. If the thing they name is not in the list, the status is "
            '"not_found". Correct your reply.')


def _others(target: Target, speech: Speech) -> list[str]:
    """The names of the entries that are not called the same as this one."""
    names = {tuple(in_order(e.item)): e.item for e in speech.entries}
    return [name for words, name in names.items() if list(words) != in_order(target.entry.item)]


def _names_another(target: Target, speech: Speech) -> bool:
    """Whether what they said is, word for word, what another entry is called."""
    others = [in_order(name) for name in _others(target, speech)]
    return any(in_order(words) in others for words in (target.said, *target.longer))


def names_asked(found: list[Target], speech: Speech) -> dict[str, str]:
    """What to ask about the names, or nothing when they are clear."""
    asked = [name_questions(number, target.said, None if target.is_listed_name else target.entry.item,
                            list(target.longer), _others(target, speech))
             for number, target in enumerate(found, 1) if target.said and not _names_another(target, speech)]
    return {key: question for questions in asked for key, question in questions.items()}


def _meant(number: int, target: Target, chances: dict[str, float], speech: Speech) -> bool | None:
    if not target.said or _names_another(target, speech):
        return None
    same = 1 if target.is_listed_name else chances.get(f"same_{number}")
    if same is None or NOT_SAME < same < CLEARLY_SAME:
        return None
    if same <= NOT_SAME:
        return False
    longer = [chances.get(f"longer_{number}_{count}", 1) for count in range(1, len(target.longer) + 1)]
    return None if max(longer, default=0) >= MAYBE_LONGER else True


def names_meant(found: list[Target], chances: dict[str, float], speech: Speech) -> tuple[bool | None, ...]:
    """Without a chance, because the check is down, only a listed name that stands alone is meant."""
    return tuple(_meant(number, target, chances, speech) for number, target in enumerate(found, 1))


def message_asked(found: list[Target], meant: tuple[bool | None, ...], speech: Speech) -> dict[str, str]:
    """What to ask about the sentence itself, or nothing when the names have settled it."""
    if any(target.unfounded for target in found):
        return {}
    # What the model took for a name may be a word such as "entry", so a missing thing needs this too.
    unnamed = any(target.earlier or not target.said or known is False for target, known in zip(found, meant))
    priced = any(reprices(target.action, speech) or known is False and target.action.amount_paise is not None
                 for target, known in zip(found, meant))
    return message_questions(unnamed=unnamed, priced=priced, talking=bool(speech.talk))


def _only_one_asked_about(entry: Entry, speech: Speech) -> bool:
    asked = {e.item.casefold() for e in speech.entries if named(e, speech.question)}
    return asked == {entry.item.casefold()}


def read_about(found: list[Target], meant: tuple[bool | None, ...], names: dict[str, float],
               message: dict[str, float], speech: Speech) -> About:
    """Without any chances, because the check is down, a reply may still agree to our question about one entry."""
    agreed = not message and all(_only_one_asked_about(target.entry, speech) for target in found)
    naming = message.get("naming", 0 if agreed else 1) >= MAYBE_NAMING
    return About(meant, all(names.get(f"other_{number}", 0) <= NO_OTHER for number in range(1, len(found) + 1)),
                 not naming and (message.get("nameless", 0) >= CLEARLY_NAMELESS or agreed), naming,
                 message.get("naming", 0) >= MAYBE_NAMING and message.get("nameless", 1) < CLEARLY_NAMELESS,
                 message.get("correction", 0) >= CLEARLY_CORRECTION)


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


def _doubt(target: Target, meant: bool | None, about: About, speech: Speech) -> str:
    action, old = target.action, target.entry
    if meant and not (target.earlier and about.naming):
        if not _which_of_a_name(action, old, speech):
            listed = "\n".join(map(entry_line, [old, *_same_name(old, speech.entries)]))
            return f"It is not clear that they mean one of these:\n{listed}\nAsk which one, by its day or amount."
    elif target.unfounded or target.said and not target.earlier or not about.nameless:
        return (f"It is not clear that they mean the entry {json.dumps(old.item, ensure_ascii=False)}. "
                "Ask which entry they mean, or whether it is a new expense.")
    elif not _pointed_at(action, old, speech):
        return "It is not clear which entry they mean. Ask which one."
    if not about.correction and reprices(action, speech):
        return f"Ask whether this is a new expense or a correction of this entry:\n{entry_line(old)}"
    return ""


def unsettled(found: list[Target], about: About, speech: Speech) -> str:
    """Why it is unclear which entry is meant, or nothing."""
    doubts = (_doubt(target, meant, about, speech) for target, meant in zip(found, about.meant))
    return next(filter(None, doubts), "")


def not_listed(actions: list[Action], found: list[Target], about: About, speech: Speech) -> bool:
    """Whether all they want changed or removed is clearly something that is not among the entries."""
    # Picking every one of several entries is about "everything", not about one missing thing.
    everything = 1 < len(speech.entries) == len({a.entry_id for a in actions})
    others = all(meant is False and not target.earlier and (target.action.amount_paise is None or about.correction)
                 for target, meant in zip(found, about.meant))
    clear = about.not_others and about.names_a_thing and not everything
    return bool(actions) and len(found) == len(actions) and clear and others
