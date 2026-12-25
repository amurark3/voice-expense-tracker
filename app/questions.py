"""Keeps only the question itself from what the model wants to ask."""
import re
import unicodedata

from app.rules import InvalidAction
from app.speech import Speech, shows_entry

MAX_QUESTION = 200
QUESTION_MARK = re.compile("[?？؟]")
BRACKETED = re.compile(r"[(\[{（]([^)\]}）]*)[)\]}）]?")
LATIN = re.compile(r"[a-z\u00c0-\u024f]", re.IGNORECASE)
ENTRY_ID = re.compile(r"(?<![a-z])ids?\s*[:#=]?\s*\d", re.IGNORECASE)
ISO_DATE = re.compile(r"\d{4}-\d{2}-\d{2}")


def _letters(text: str) -> int:
    """Vowel signs count too, because Python does not see them as letters."""
    return sum(char.isalpha() or unicodedata.category(char).startswith("M") for char in text)


def _mostly_latin(text: str) -> bool:
    return 2 * len(LATIN.findall(text)) > _letters(text)


def _only_question(text: str) -> str:
    end = QUESTION_MARK.search(text)
    return (text[:end.end()] if end else text).strip()


def _translated(question: str) -> bool:
    """Whether brackets hold words in other letters than the rest of the question."""
    rest = _mostly_latin(BRACKETED.sub("", question))
    return any(_letters(inside) and _mostly_latin(inside) != rest for inside in BRACKETED.findall(question))


def _foreign(question: str, speech: Speech) -> bool:
    """Whether it is in Latin letters for someone who does not use them."""
    return (speech.language != "en-IN" and _mostly_latin(question)
            and not _mostly_latin(" ".join(speech.texts)))


def clean_question(value, speech: Speech) -> str:
    question = _only_question(value) if isinstance(value, str) else ""
    if (not _letters(question) or len(question) > MAX_QUESTION or len(question.splitlines()) > 1
            or ENTRY_ID.search(question) or ISO_DATE.search(question) or shows_entry(question, speech.entries)):
        raise InvalidAction("bad question")
    if _translated(question) or _foreign(question, speech):
        raise InvalidAction("write only the question, in the person's own script, without a translation or a note")
    return question
