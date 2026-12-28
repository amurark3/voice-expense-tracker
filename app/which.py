"""Whether the entries to change or delete are the ones the person means."""
import json
import re
from dataclasses import dataclass
from datetime import date

from app.called import is_called, says_nothing
from app.checks import unused
from app.goal_parts import ambiguous_day, expenses, parts
from app.instructions import (
    ALSO, ELSE, KEPT, MAYBE_ELSE, NEWEST, ONLY_POINTS, SAME, THIS_ONE, also_question, entry_questions, named_question, newest_question,
    this_question)
from app.names import closeness, find_name, is_named, only_corrects, same_words, says_more, without
from app.number_words import number_words, said_in_words
from app.plain_words import AND_WORDS, only_points, says_and
from app.pointing import says_last
from app.pot_words import SIGNS
from app.rules import Action
from app.speech import Speech, days_said, entry_line, exact, in_order, spoken_numbers
from app.store import Entry
from app.wording import plain

# More questions than this are not sent, but asked about.
MAX_QUESTIONS = 40
# Beside a name these only say what to do with its entry.
ORDERS = frozenset(in_order(
    "take get rid off out list book could can you hey ok thanks thank kar karo daalo dalo rakho move make set put fix should must please "
    "कर करो डालो रखो করো করে કરો કરી ਕਰ ਕਰੋ କର கொஞ்சம் చేయి ಮಾಡಿ ആക്കൂ"))
NAME_IT = ('"said_item" is what the person called it, and null when they only point to an entry, such as "the last one". '
           'If what they mean is not in the list, the status is "not_found". If it is not clear, the status is "ask".')


_PARTS = re.compile(r"(?<!\d)[,;:]|[,;:](?!\d)|[।|]|\.(?=\s|$)|(?<!hundred)\s+(?:" + "|".join(map(re.escape, sorted(AND_WORDS))) + r")\s+", re.I)


@dataclass(frozen=True)
class Doubt:
    """What stands in the way of a reply. An empty one means that nothing does."""
    look: str = ""  # what the model should look at again, once
    ask: str = ""  # why only a question to the person will do, when it cannot look again
    known: bool = True  # an expense is meant, so that "off_topic" after the look means that it is not in the list


@dataclass(frozen=True)
class Target:
    """An entry to change or delete, with what the person called it, or nothing when they only pointed at it."""
    action: Action
    entry: Entry
    called: str  # which of the entry's own names they used, or the one on the page
    name: str
    heard: bool  # code finds the name in what was said


def _target(action: Action, speech: Speech) -> Target:
    entry, names = speech.entry(action), speech.names(speech.entry(action))
    listed = next((name for find in (find_name, is_named) for name in names if find(name, speech.whole)), "")
    # "The last one" is no name, though the model may give it as one.
    given = "" if only_points(action.said) and not listed else action.said
    return Target(action, entry, listed or names[-1], given or listed,
                  bool(listed or find_name(given, speech.whole)))


def targets(actions: list[Action], speech: Speech) -> list[Target]:
    return [_target(action, speech) for action in actions if action.type != "add"]


def _corrects_plainly(target: Target, speech: Speech) -> bool:
    """Whether they say only the entry's name, its amount and a new one, so that nothing else can be meant."""
    action, old = target.action, target.entry
    return (not speech.talk and action.amount_paise not in (None, old.amount_paise)
            and {action.amount_paise, old.amount_paise} <= _amounts(speech.texts, speech) and only_corrects(target.called, speech.text))


def _own_parts(found: list[Target], speech: Speech) -> list[str]:
    """What to read about each entry. "Remove the mangoes and make the broom 80" says two things, and beside the other one
    each entry looks as if something else was meant. Every part must say by itself what to do, or "the tea and coffee mugs"
    would become the tea."""
    whole = [speech.whole] * len(found)
    if speech.talk or speech.expense_texts is not None or len(found) < 2 or not all(target.heard for target in found):
        return whole
    parts = [part.strip() for part in _PARTS.split(speech.text) if part.strip()]
    own = []
    for target in found:
        mine = [part for part in parts if _says(target, part)]
        if len(mine) != 1 or any(_says(other, mine[0]) for other in found if other is not target) or not _orders(target, mine[0]):
            return whole
        own.append(mine[0])
    return own


def _says(target: Target, part: str) -> bool:
    return bool(find_name(target.called, part) or is_named(target.called, part))


def _orders(target: Target, part: str) -> bool:
    if target.action.type == "delete":
        return bool(SIGNS["remove"].search(plain(part)))
    return target.action.amount_paise in exact(spoken_numbers([part])) | said_in_words([part])


def questions(found: list[Target], speech: Speech) -> dict[str, str]:
    """What to ask about the entries, all in one request. Nothing for a listed name that was said and no more."""
    asked = {}
    for (number, target), part in zip(enumerate(found, 1), _own_parts(found, speech)):
        if target.name:
            if _kept(target, speech):
                asked |= this_question(number, speech.whole, target.entry, speech.today)
            elif _untold(target, speech):
                for place, entry in enumerate([target.entry, *_namesakes(target, speech)]):
                    asked |= this_question(f"{number}_{place}" if place else number, speech.whole, entry, speech.today)
            asked |= entry_questions(number, part, target.called, None if _is_its_name(target, speech) else target.name,
                                     says_more(target.called, part) and not _corrects_plainly(target, speech))
    if any(not target.heard and (target.action.said or not only_points(speech.text)) for target in found):
        asked |= named_question(speech.whole)
        if not speech.talk and not only_points(speech.text) and says_last(speech.text):
            asked |= newest_question(speech.text)
    if found and all(target.name for target in found) and says_and(speech.text):
        asked |= also_question(speech.whole, [target.called for target in found])
    return asked


def _is_its_name(target: Target, speech: Speech) -> bool:
    """Whether what they called it is the name of this entry and of no other thing in the list."""
    if any(same_words(target.name, name) for name in speech.names(target.entry)):
        return True
    fitting = [entry for entry in speech.entries if any(is_called(name, target.name, entry.category) for name in speech.names(entry))]
    return target.entry in fitting and all(plain(entry.item) == plain(target.entry.item) for entry in fitting)


def _untold(target: Target, speech: Speech) -> bool:
    """Whether others have that name, and code cannot tell which one is meant although they say more than the name."""
    return bool(not speech.talk and _namesakes(target, speech) and says_more(target.called, speech.text)
                and _picked(target.action, target.entry, _namesakes(target, speech), speech.texts, speech) is None)


def _kept(target: Target, speech: Speech) -> bool:
    """Whether they also give the amount or day of another entry of that name, which they may want to keep."""
    rivals, old = _namesakes(target, speech), target.entry
    amounts, days = _amounts(speech.texts, speech) - {target.action.amount_paise}, _days(speech.texts, target.entry, speech)
    return any(e.amount_paise in amounts - {old.amount_paise} or e.day in days - {old.day} for e in rivals)


def _fits_another(target: Target, speech: Speech) -> bool:
    """Whether the name is closer to that of another entry."""
    return any(_closeness(entry, target.name, speech) > _closeness(target.entry, target.name, speech)
               for entry in speech.entries)


def _closeness(entry: Entry, name: str, speech: Speech) -> int:
    return max(closeness(own, name) for own in speech.names(entry))


def _names_an_entry(speech: Speech) -> bool:
    """Whether they said the name of any entry, in any form. Then the message does more than point."""
    return any(is_named(name, text) for text in speech.texts for entry in speech.entries for name in speech.names(entry))


def _else_from(target: Target, speech: Speech) -> float:
    """From which chance on something other than the entry may be meant. Words that code does not know could be about
    a repair, a part or an accessory, unless they also say what the entry cost."""
    if speech.talk or target.entry.amount_paise in _amounts(speech.texts, speech):
        return ELSE
    # The category that they move it to is no part of the thing.
    names = {name for entry in speech.entries for name in speech.names(entry)} | {target.name, target.action.category or ""}
    spoken = {word for name in names for word in in_order(find_name(name, speech.text))} | number_words(speech.text) | ORDERS | AND_WORDS
    unknown = [word for word in in_order(speech.text) if word not in spoken and not says_nothing(word, target.entry.category)]
    return MAYBE_ELSE if unknown else ELSE


def _something_else(target: Target, about: str) -> Doubt:
    item = json.dumps(target.entry.item, ensure_ascii=False)
    return Doubt(f"Check before this is saved. {about} {item}. {NAME_IT}",
                 f"{about} {item}. Ask which entry they mean, or whether it is a new expense.")


def _borrowed(target: Target, speech: Speech) -> bool:
    """If only the goal mentions the target, the split may have swallowed an entry date. Ask."""
    entry_words = list(speech.expense_texts)
    if any(map(ambiguous_day, speech.texts)):
        return True
    if target.name and any(find_name(target.name, t) for t in speech.texts) and not any(
            find_name(target.name, t) for t in entry_words):
        return True
    if target.action.day in days_said(speech.texts, speech.today) - days_said(entry_words, speech.today):
        return True
    return target.action.amount_paise in exact(spoken_numbers(speech.texts)) - _amounts(speech.texts, speech)


def _target_doubt(number: int, target: Target, asked: dict[str, str], chances: dict[str, float], speech: Speech) -> Doubt:
    if speech.expense_texts is not None and _borrowed(target, speech):
        return Doubt(ask="Ask for the entry, its day and price separately from the goal.")
    if target.name and _fits_another(target, speech):
        return _something_else(target, "The name they said is another entry's, and not")
    if any(key not in chances for key in (f"same_{number}", f"other_{number}", f"this_{number}", "named") if key in asked):
        return Doubt(ask="It is not clear which entry they mean. Ask which one.")
    other = chances.get(f"same_{number}", 1) < SAME or chances.get(f"other_{number}", 0) >= _else_from(target, speech)
    points = not target.heard and not _names_an_entry(speech) and chances.get("named", 0) <= ONLY_POINTS
    # Whatever the message seems to name, a doubt about the name given comes first.
    if other or not points and not target.name:
        return _something_else(target, "They seem to mean something other than the entry")
    if points:
        newest = chances.get("newest", 0) >= NEWEST
        return Doubt() if _pointed_at(target.action, target.entry, speech, newest) else _another_pointed_at(target, speech, newest)
    told = _told_apart(number, asked, chances) or _which_of_a_name(target, speech)
    if not told or chances.get(f"this_{number}", 1) < THIS_ONE:
        listed = "\n".join(entry_line(entry, speech.shown) for entry in [target.entry, *_namesakes(target, speech)])
        return Doubt(ask=f"It is not clear that they mean one of these:\n{listed}\nAsk which one, by its day or amount.")
    return Doubt()


def _told_apart(number: int, asked: dict[str, str], chances: dict[str, float]) -> bool:
    """Whether the check is sure of this entry, and as sure that it is none of the others of that name."""
    others = [chances.get(key, 1) for key in asked if key.startswith(f"this_{number}_")]
    return bool(others) and chances.get(f"this_{number}", 0) >= SAME and max(others) <= KEPT


def _another_pointed_at(target: Target, speech: Speech, newest: bool) -> Doubt:
    """The entry that the day, the amount or "the last one" does pick, for one more look at the list."""
    ask = "It is not clear which entry they mean. Ask which one."
    fitting = [entry for entry in speech.entries if entry.id != target.entry.id and _pointed_at(target.action, entry, speech, newest)]
    if len(fitting) != 1 or speech.talk:
        return Doubt(ask=ask)
    return Doubt("Check before this is saved. They name no thing, and what they say fits only this entry:\n"
                 f"{entry_line(fitting[0], speech.shown)}\nIf they mean it, act on it. If not, the status is \"ask\".", ask)


def entry_doubt(found: list[Target], asked: dict[str, str], chances: dict[str, float], speech: Speech) -> Doubt:
    """The first doubt about any of the entries."""
    doubts = (_target_doubt(number, target, asked, chances, speech) for number, target in enumerate(found, 1))
    return next((doubt for doubt in doubts if doubt != Doubt()), _forgotten(found, asked, chances))


def _forgotten(found: list[Target], asked: dict[str, str], chances: dict[str, float]) -> Doubt:
    """A doubt when they want a second thing changed, of which the reply says nothing."""
    if "also" not in asked or chances.get("also", 1) < ALSO:
        return Doubt()
    names = json.dumps([target.called for target in found], ensure_ascii=False)
    about = f"They seem to want something else changed or removed as well, besides {names}."
    return Doubt(f"Check before this is saved. {about} If it is in the list, add its action. If it is not, the status is "
                 '"ask": say that it is not in the list, and ask whether to go on without it.',
                 f"{about} Say that it is not in the list, and ask whether to go on without it.")


def named_too(found: list[Target]) -> bool:
    """Whether every new amount is for an entry that they named, and not only pointed at."""
    return all(target.name for target in found if target.action.amount_paise is not None)


def new_or_not(found: list[Target], speech: Speech) -> str:
    """Why it is unclear whether a new amount is a purchase, unless the sentence is a correction."""
    entry = next((target.entry for target in found if _reprices(target.action, speech)), None)
    return entry and f"Ask whether this is a new expense or a correction of this entry:\n{entry_line(entry, speech.shown)}" or ""


def _namesakes(target: Target, speech: Speech) -> list[Entry]:
    """The other entries that have the name they used, also if only the page shows them so."""
    # When it was said in another script, code cannot tell which of the entry's names it was.
    used = [target.called] if find_name(target.called, speech.whole) else speech.names(target.entry)
    return [entry for entry in speech.entries if entry.id != target.entry.id
            and any(same_words(name, one) for name in speech.names(entry) for one in used)]


def _reprices(action: Action, speech: Speech) -> bool:
    """A new amount given without the old one, which could also be a new purchase."""
    if action.type != "change" or action.amount_paise is None or speech.talk:
        return False
    return speech.entry(action).amount_paise not in {action.amount_paise, *_amounts(speech.texts, speech)}


def _days(texts: list[str], entry: Entry, speech: Speech) -> set[date]:
    """The days that were said, apart from one in the entry's own name, such as "sunday market", or one from which on
    they want to save."""
    if speech.expense_texts is not None:
        texts = expenses(texts)
    return days_said([without(speech.names(entry), text) for text in texts], speech.today)


def _amounts(texts: list[str], speech: Speech) -> set[int]:
    """The amounts that were said, apart from those of a savings goal."""
    if speech.expense_texts is None:
        return exact(spoken_numbers(texts)) | said_in_words(texts)
    # If the wording is unfamiliar, a single occurrence claimed by the goal cannot identify an entry.
    goals = [part for text in texts for part in parts(text)[1]]
    uncertain = speech.elsewhere - exact(spoken_numbers(goals))
    return exact(spoken_numbers(expenses(texts))) - uncertain


def _picked(action: Action, old: Entry, rivals: list[Entry], texts: list[str], speech: Speech) -> bool | None:
    """Whether the amount or day said picks this entry from its rivals, or None when neither tells."""
    amounts = _amounts(texts, speech) - {action.amount_paise}
    # A day said while moving an entry to another day may be the new one.
    days = _days(texts, old, speech) if action.day in (None, old.day) else set()
    # Only an entry of the day that was said, whatever else fits.
    if days and old.day not in days:
        return False
    if old.amount_paise in amounts and all(e.amount_paise != old.amount_paise for e in rivals):
        return True
    if days and all(e.day != old.day for e in rivals):
        return True
    return False if amounts & {e.amount_paise for e in rivals} - {old.amount_paise} else None


def _which_of_a_name(target: Target, speech: Speech) -> bool:
    action, old, rivals = target.action, target.entry, _namesakes(target, speech)
    # "Saw it today: tea was 45, not 40" is about the tea for 40, whenever that was.
    if not rivals and action.amount_paise is not None and old.amount_paise in _amounts(speech.texts, speech):
        return True
    picked = _picked(action, old, rivals, speech.texts, speech)
    if picked is not None:
        return picked
    return (not rivals or old.amount_paise in exact(spoken_numbers([speech.question]))
            or old.day in _days([speech.question], old, speech))


def _pointed_at(action: Action, old: Entry, speech: Speech, newest: bool) -> bool:
    """For a sentence that names nothing: whether what it does say, or our question, leads to this entry.

    newest: the check is sure that they mean the entry that was written down last."""
    rivals = [e for e in speech.entries if e.id != old.id]
    picked = _picked(action, old, rivals, [speech.text], speech)
    if picked is not None:
        return picked
    if speech.talk:
        return bool(_picked(action, old, rivals, [speech.question], speech))
    # A word that code does not know could say which one, such as "the first".
    latest = old.id == max(e.id for e in speech.entries) and (newest or only_points(speech.text))
    return latest and not days_said([speech.text], speech.today) and not unused([action], speech)


def answered(speech: Speech) -> Entry | None:
    """The one entry that the amount or day said picks from several of a name, so that nobody need ask which one."""
    named = [e for e in speech.entries if any(find_name(name, text) for name in speech.names(e) for text in speech.texts)]
    amounts = _amounts(speech.texts, speech)
    alike = [e for e in named if any(e.id != one.id and plain(e.item) == plain(one.item) for one in named)]
    days = set().union(*(_days(speech.texts, e, speech) for e in alike))
    picked = [e for e in alike if (e.amount_paise in amounts or not amounts) and (e.day in days or not days)]
    return picked[0] if len(picked) == 1 and (amounts or days) else None


def told_by_amount_or_day(speech: Speech) -> Entry | None:
    """The one entry of an amount that was said, or of the day when no amount was."""
    amounts, days = _amounts([speech.text], speech), days_said([speech.text], speech.today)
    fitting = [e for e in speech.entries if (e.amount_paise in amounts if amounts else e.day in days)]
    return fitting[0] if len(fitting) == 1 else None


def listed_names(speech: Speech) -> list[str]:
    """The names of entries that code finds in the message."""
    return list(dict.fromkeys(name for e in speech.entries for name in speech.names(e) if find_name(name, speech.text)))
