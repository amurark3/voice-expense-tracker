"""What the person called the entries they want changed or removed, and what to ask about those names."""
from dataclasses import dataclass, replace

from app.instructions import MAYBE_LONGER, MAYBE_PLACED, longer_questions, name_questions, placed_questions
from app.names import (
    NEARBY, closeness, find_name, occurrences, phrases, places, same_words, stands_alone, without)
from app.rules import Action
from app.speech import Speech, in_order, named
from app.store import Entry

# More than this in one request is not checked but asked about.
MAX_PHRASES = 48
MAX_PLACES = 40


@dataclass(frozen=True)
class Target:
    """An entry to change or delete, with the name the person gave, in the words they spoke."""
    action: Action
    entry: Entry
    said: str = ""
    claimed: str = ""  # what the model gave as the name, if only the entry's own name was found instead
    earlier: bool = False  # the name is not in the latest message but in one before it
    asked: str = ""  # the entry's name as our own question had it, when the person gave none
    unfounded: bool = False  # the model gave a name nobody said, or none although the entry's name was said
    longer: tuple[str, ...] = ()  # the name with the words beside it, which could make it another thing

    @property
    def compared(self) -> str:
        """The name to compare with the entry's."""
        return self.claimed or self.said

    @property
    def is_listed_name(self) -> bool:
        return same_words(self.compared, self.entry.item)


def _others(entry: Entry, speech: Speech) -> list[str]:
    """The names of the entries that are not called the same as this one."""
    names = {"".join(in_order(e.item)): e.item for e in speech.entries}
    return [name for name in names.values() if not same_words(name, entry.item)]


def _fits_another(given: str, entry: Entry, speech: Speech) -> bool:
    """Whether another entry's name is closer to this one."""
    return any(closeness(name, given) > closeness(entry.item, given) for name in _others(entry, speech))


def names_another(target: Target, speech: Speech) -> bool:
    """Whether code can tell that they may mean another entry, by the name given or a longer one around it."""
    others = _others(target.entry, speech)
    given = filter(None, (target.action.said, target.said))
    return (any(_fits_another(name, target.entry, speech) for name in given)
            or any(same_words(phrase, name) for phrase in target.longer for name in others))


def _whole(entry: Entry, text: str) -> str:
    """The entry's own name, if it was said word for word."""
    found = find_name(entry.item, text)
    return found if found and same_words(found, entry.item) else ""


def _named_in(action: Action, entry: Entry, text: str, speech: Speech) -> Target | None:
    """The name given, or the entry's whole name when the one given is a part of it or was not said."""
    given, whole = find_name(action.said, text), _whole(entry, text)
    if whole and not _fits_another(action.said, entry, speech) and (not given or find_name(given, whole)):
        given, claimed = whole, "" if given else action.said
    else:
        claimed = ""
    return Target(action, entry, given, claimed, longer=tuple(phrases(given, text))) if given else None


def _target(action: Action, speech: Speech) -> Target:
    entry = speech.entry(action)
    found = _named_in(action, entry, speech.text, speech)
    # Without a name from the model, one that code finds may only be named in passing, or be one of two.
    alone = found and stands_alone(found.said, speech.text)
    if found and (action.said or alone and not _listed_in(without([found.said], speech.text), speech)):
        return found
    if found or named(entry, speech.text):
        return Target(action, entry, unfounded=True)
    before = (_named_in(action, entry, text, speech) for text in reversed(speech.texts[:-1])) if action.said else ()
    earlier = next(filter(None, before), None)
    if earlier:
        return replace(earlier, earlier=True)
    # A name that only our own question has was not given by the person, who may still agree to it.
    asked = _whole(entry, speech.question)
    invented = bool(action.said) and not find_name(action.said, speech.question)
    return Target(action, entry, asked=asked, unfounded=invented, longer=tuple(phrases(asked, speech.question)))


def _apart(target: Target, found: list[Target]) -> Target:
    """Without the phrases that reach the next thing they want changed, as "tea and milk" does from "tea"."""
    starts = {in_order(other.said)[0] for other in found if other.said and other.said != target.said}
    ends = {in_order(other.said)[-1] for other in found if other.said and other.said != target.said}
    name = in_order(target.said)

    def reaches(phrase: list[str]) -> bool:
        if len(phrase) < len(name) + NEARBY:
            return False
        return phrase[-1] in starts if phrase[:len(name)] == name else phrase[0] in ends

    return replace(target, longer=tuple(phrase for phrase in target.longer if not reaches(in_order(phrase))))


def targets(actions: list[Action], speech: Speech) -> list[Target]:
    found = [_target(action, speech) for action in actions if action.type != "add"]
    return [_apart(target, found) for target in found]


def _placings(found: list[Target], speech: Speech) -> dict[str, tuple[int, str, str]]:
    """For names that were given but not found: each question's key, with the target, the words and the name."""
    listed = {f"placed_{number}_{count}": (number, words, target.action.said)
              for number, target in enumerate(found) if target.unfounded and target.action.said
              for count, words in enumerate(places(len(in_order(target.action.said)), speech.text), 1)}
    return listed if len(listed) <= MAX_PLACES else {}


def places_asked(found: list[Target], speech: Speech) -> dict[str, str]:
    """Which words of the message are the name, when the model wrote it in another script or without its ending."""
    return {key: placed_questions(words, name) for key, (_, words, name) in _placings(found, speech).items()}


def placed(found: list[Target], chances: dict[str, float], speech: Speech) -> list[Target]:
    """The targets with the names that are now found. What they mean is still to be checked."""
    best = {}
    for key, (number, words, _) in _placings(found, speech).items():
        chance = chances.get(key, 0)
        if chance >= max(MAYBE_PLACED, best.get(number, (0, ""))[0]):
            best = {**best, number: (chance, words)}
    return [_apart(replace(target, said=best[number][1], unfounded=False,
                           longer=tuple(phrases(best[number][1], speech.text))), found) if number in best else target
            for number, target in enumerate(found)]


def names_doubt(found: list[Target]) -> str:
    """What to check again when a name was not copied from what was said."""
    if not any(target.unfounded for target in found):
        return ""
    return ('Every "said_item" must be copied letter for letter from what the person said, in their script and in full, '
            "and it is null only when they name nothing. If the thing they name is not in the list, the status is "
            '"not_found". Correct your reply.')


def too_many(found: list[Target]) -> bool:
    return sum(len(target.longer) for target in found) > MAX_PHRASES


def names_asked(found: list[Target], speech: Speech) -> dict[str, str]:
    """What to ask about the names, or nothing when they are clear or too many."""
    if too_many(found):
        return {}
    def listed(target: Target) -> str | None:
        return None if target.asked or target.is_listed_name else target.entry.item

    asked = [name_questions(number, target.compared, listed(target), _others(target.entry, speech))
             | longer_questions(number, target.said or target.asked, list(target.longer))
             for number, target in enumerate(found, 1)
             if (target.said or target.asked) and not names_another(target, speech)]
    return {key: question for questions in asked for key, question in questions.items()}


def is_longer(number: int, target: Target, chances: dict[str, float]) -> bool:
    """Whether the name may be a part of another thing's name. Without an answer it may."""
    return any(chances.get(f"longer_{number}_{count}", 1) >= MAYBE_LONGER
               for count in range(1, len(target.longer) + 1))


def _listed_in(text: str, speech: Speech) -> list[str]:
    """The names of entries that this text has, each as it was said."""
    return list(dict.fromkeys(filter(None, (find_name(entry.item, text) for entry in speech.entries))))


def listed_beside(found: list[Target], speech: Speech) -> bool:
    """Whether an entry's name was said apart from the names that are not in the list."""
    unlisted = [target.said for target in found if not same_words(target.said, target.entry.item)]
    return bool(_listed_in(without(unlisted, speech.text), speech))


@dataclass(frozen=True)
class Overlap:
    """The listed names that code finds in the message, each time they were said with what they could be part of."""
    said: tuple[tuple[str, tuple[str, ...]], ...]

    @property
    def questions(self) -> dict[str, str]:
        asked = [longer_questions(number, name, list(longer)) for number, (name, longer) in enumerate(self.said, 1)]
        questions = {key: question for some in asked for key, question in some.items()}
        return questions if len(questions) <= MAX_PHRASES else {}

    def is_said(self, chances: dict[str, float]) -> bool:
        """Whether one of them stands for itself, at least once. Without an answer it may."""
        return any(all(chances.get(f"longer_{number}_{count}", 0) < MAYBE_LONGER for count in range(1, len(longer) + 1))
                   for number, (_, longer) in enumerate(self.said, 1))


def overlap(speech: Speech) -> Overlap:
    names = dict.fromkeys(filter(None, (_whole(entry, speech.text) for entry in speech.entries)))
    return Overlap(tuple((name, tuple(longer)) for name in names for longer in occurrences(name, speech.text)))


def unseen(speech: Speech) -> list[str]:
    """The names that the message does not have word for word. They may be there with an ending or in another script."""
    return list(dict.fromkeys(e.item for e in speech.entries if not _whole(e, speech.text)))
