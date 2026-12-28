"""Keeps only the question itself from what the model wants to ask."""
import re
import unicodedata

from app.i18n import HINGLISH, LATIN_LETTERS
from app.letters import block_of
from app.rules import InvalidAction
from app.speech import Speech, shows_entry

MAX_QUESTION = 200
ENGLISH = "en-IN"
QUESTION_MARK = re.compile("[?？؟]")
BRACKETED = re.compile(r"[(\[{（]([^)\]}）]*)[)\]}）]?")
MARKUP = re.compile(r"[<>{}*`]")
RUPEES = re.compile(r"\b(?:rs|inr)\b", re.IGNORECASE)
LATIN = re.compile(r"[a-z\u00c0-\u024f]", re.IGNORECASE)
ENTRY_ID = re.compile(r"(?<![a-z])ids?\s*[:#=]?\s*\d", re.IGNORECASE)
ISO_DATE = re.compile(r"\d{4}-\d{2}-\d{2}")


def _letters(text: str) -> int:
    """Vowel signs count too, because Python does not see them as letters."""
    return sum(char.isalpha() or unicodedata.category(char).startswith("M") for char in text)


def _mostly_latin(text: str) -> bool:
    return 2 * len(LATIN.findall(text)) > _letters(text)


def _without_strays(text: str) -> str:
    """A question in an Indian script up to a letter of a far one. The model sometimes ends with one instead of a mark."""
    indian = sum(char.isalpha() and block_of(char) is not None for char in text)
    if 2 * indian <= sum(char.isalpha() for char in text):
        return text
    text = text.replace("؟", "?")
    stray = next((i for i, char in enumerate(text) if char.isalpha() and block_of(char) is None and not LATIN.match(char)), None)
    if stray is None:
        return text
    before = text[:stray].rstrip()
    return before if not before or QUESTION_MARK.search(before) else before + "?"


def _only_question(text: str) -> str:
    text = _without_strays(text)
    end = QUESTION_MARK.search(text)
    return (text[:end.end()] if end else text).strip()


def _translated(question: str, english: bool) -> bool:
    """Whether brackets hold words in letters of another language, beside a question in the person's own."""
    if _mostly_latin(BRACKETED.sub("", question)) != english:
        return False
    inside = [RUPEES.sub("", words) for words in BRACKETED.findall(question)]
    return any(_letters(words) and _mostly_latin(words) != english for words in inside)


def _foreign(question: str, speech: Speech) -> bool:
    """Whether it is in letters the person's page does not use. On a Hinglish page Hindi is in Latin letters too."""
    if speech.language == HINGLISH:
        return not _mostly_latin(question)
    return (speech.language not in LATIN_LETTERS and _mostly_latin(question)
            and not _mostly_latin(" ".join(speech.texts)))


def clean_question(value, speech: Speech) -> str:
    question = _only_question(value) if isinstance(value, str) else ""
    if (not _letters(question) or len(question) > MAX_QUESTION or len(question.splitlines()) > 1
            or any(pattern.search(question) for pattern in (MARKUP, ENTRY_ID, ISO_DATE))
            or shows_entry(question, speech.entries) or not QUESTION_MARK.search(question) and len(question.split()) < 2):
        raise InvalidAction("bad question")
    if _translated(question, speech.language in LATIN_LETTERS) or _foreign(question, speech):
        own = "Latin letters" if speech.language == HINGLISH else "the person's own script"
        raise InvalidAction(f"write only the question, in {own}, without a translation or a note")
    return question
