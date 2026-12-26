"""The name the person gave to the thing they want changed or removed, checked against what was said."""
import unicodedata
from itertools import takewhile

from app.speech import DAY_BEFORE_WORDS, TODAY_WORDS, YESTERDAY_WORDS, in_order

NEARBY = 2
# In Malayalam a name may end in one of these, which its other forms do not keep.
CHILLU = "ൺൻർൽൾൿ"
MIN_STEM = 2


def _stem(word: str) -> str:
    """The word without a last vowel sign, which an ending often replaces: "ಹಾಲು" becomes "ಹಾಲಿನ"."""
    end = len(word)
    while end > MIN_STEM and (unicodedata.category(word[end - 1]).startswith("M") or word[end - 1] in CHILLU):
        end -= 1
    return word[:end]


def _runs(words: list[str], length: int) -> list[list[str]]:
    """Every so many words that follow each other."""
    return [words[start:start + length] for start in range(len(words) - length + 1)]


def _is_form(spoken: list[str], name: list[str]) -> bool:
    """Whether these are the words of the name, perhaps with endings."""
    return len(spoken) == len(name) and all(word.startswith(_stem(part)) for word, part in zip(spoken, name))


def find_name(name: str, text: str) -> str:
    """The name in the words that were spoken, which may have endings, or nothing if it was not said."""
    sought = in_order(name)
    if not any(map(str.isalnum, "".join(sought))):
        return ""
    spoken = _runs(in_order(text), len(sought))
    return " ".join(sought if sought in spoken else next((words for words in spoken if _is_form(words, sought)), []))


def closeness(name: str, given: str) -> int:
    """2 when both have the same words, 1 when one has other endings, and otherwise 0."""
    one, other = in_order(name), in_order(given)
    if not one or not other:
        return 0
    return 2 if one == other else int(_is_form(one, other) or _is_form(other, one))


def _may_belong(word: str) -> bool:
    """Whether a word beside a name could be more of that name: not a number or a day."""
    first = next(filter(str.isalnum, word), "")
    return not first.isdigit() and word not in TODAY_WORDS | YESTERDAY_WORDS | DAY_BEFORE_WORDS


def places(length: int, text: str) -> list[str]:
    """Every so many words of the text that could be a name, each once."""
    runs = _runs(in_order(text), length)
    return list(dict.fromkeys(" ".join(words) for words in runs if any(map(_may_belong, words))))


def occurrences(spoken: str, text: str) -> list[list[str]]:
    """For each time the name was said, the name with the words beside it, nearest first.

    Each could be the longer name of another thing. Punctuation does not end one, because a recogniser may put it
    anywhere."""
    name, words, found = in_order(spoken), in_order(text), []
    for start, run in enumerate(_runs(words, len(name))):
        if not name or run != name:
            continue
        before = list(takewhile(_may_belong, reversed(words[:start])))[:NEARBY]
        after = list(takewhile(_may_belong, words[start + len(name):]))[:NEARBY]
        beside = [[*reversed(before[:count]), *name] for count in range(1, len(before) + 1)]
        found.append([" ".join(phrase) for phrase in
                      [*beside, *([*name, *after[:count]] for count in range(1, len(after) + 1))]])
    return found


def phrases(spoken: str, text: str) -> list[str]:
    """What each time the name was said could be part of, each once."""
    return list(dict.fromkeys(phrase for found in occurrences(spoken, text) for phrase in found))


def without(spoken: list[str], text: str) -> str:
    """The text with these names taken out, so that words on both sides do not come together."""
    words = in_order(text)
    for name in map(in_order, spoken):
        for start, run in enumerate(_runs(words, len(name))):
            if name and run == name:
                words = [*words[:start], *["-"] * len(name), *words[start + len(name):]]
    return " | ".join(words)
