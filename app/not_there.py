"""Before anybody is told that an expense is not in the list: whether an entry may be meant after all."""
import json
from collections.abc import Callable

from app.checks import not_found_doubt
from app.instructions import CLEARLY_ELSE, NAMES_ONLY, ONLY_POINTS, SAME, entry_questions, meant_question, named_question
from app.speech import Speech, entry_line, spoken_numbers
from app.store import Entry
from app.which import MAX_QUESTIONS, Doubt, listed_names, told_by_amount_or_day

Decide = Callable[[dict, dict[str, str]], dict[str, float]]
MOST_ENTRIES = 30  # of the newest, whose names are compared with what was said


def _names_meant(decide: Decide, speech: Speech, names: list[str]) -> list[str]:
    """The listed names in the message that are the thing itself."""
    asked = {key: question for number, name in enumerate(names, 1)
             for key, question in entry_questions(number, speech.whole, name, None, True).items()}
    chances = decide(NAMES_ONLY, asked) if len(asked) <= MAX_QUESTIONS else {}
    return [name for number, name in enumerate(names, 1) if chances.get(f"other_{number}", 0) < CLEARLY_ELSE]


def _unheard(decide: Decide, speech: Speech) -> tuple[list[str], Entry | None]:
    """The entries that may be meant though code finds no name in the message: those called by another word, and the one
    that an amount or a day fits, when nothing is named beside it."""
    newest = sorted(speech.entries, key=lambda entry: -entry.id)[:MOST_ENTRIES]
    names, told = list(dict.fromkeys(entry.item for entry in newest)), told_by_amount_or_day(speech)
    asked = {key: question for number, name in enumerate(names, 1) for key, question in meant_question(number, speech.text, name).items()}
    chances = decide(NAMES_ONLY, asked | (named_question(speech.text) if told else {}))
    pointed = told if chances.get("named", 1) <= ONLY_POINTS else None
    return [name for number, name in enumerate(names, 1) if chances.get(f"meant_{number}", 0) >= SAME], pointed


def missing_doubt(decide: Decide, speech: Speech) -> Doubt:
    """What the model should look at again, or why only a question will do once it has looked."""
    names = listed_names(speech)
    if names:
        meant = _names_meant(decide, speech, names)
        return Doubt(not_found_doubt(speech, meant), _which_one(meant))
    # In a conversation the thing may have been named before, and for a number in digits the model looks again anyway.
    known = speech.talk or spoken_numbers([speech.text]) or not speech.entries
    names, pointed = ([], None) if known else _unheard(decide, speech)
    if pointed:
        return Doubt(f"{not_found_doubt(speech, [pointed.item])}\nWhat they say fits this entry:\n{entry_line(pointed, speech.shown)}",
                     _which_one([pointed.item]))
    return Doubt(not_found_doubt(speech, names), _which_one(names))


def _which_one(names: list[str]) -> str:
    return f"They seem to mean {json.dumps(names, ensure_ascii=False)}. Ask which entry they mean." if names else ""
