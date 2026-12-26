"""The name the person gave to the thing they want changed or removed, checked against what was said."""
import re
import unicodedata
from itertools import takewhile

from app.speech import DAY_BEFORE_WORDS, TODAY_WORDS, YESTERDAY_WORDS, in_order

# Not a comma: "chai, patti" may still be one name.
PAUSE = re.compile(r"[.!?।;:()\"\n]+")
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


def _runs(parts: list[str], length: int) -> list[tuple[list[str], int]]:
    """Every place where so many words follow each other: the words of that part, and where they start in it."""
    split = [in_order(part) for part in parts]
    return [(words, start) for words in split for start in range(len(words) - length + 1)]


def find_name(name: str, text: str) -> str:
    """The name in the words that were spoken, which may have endings, or nothing if it was not said."""
    sought = in_order(name)
    if not any(map(str.isalnum, "".join(sought))):
        return ""
    # A name may hold a full stop itself, as in "Dr. Rao".
    spoken = [words[start:start + len(sought)] for words, start in _runs([text], len(sought))]
    inflected = (words for words in spoken
                 if all(word.startswith(_stem(part)) for word, part in zip(words, sought)))
    return " ".join(sought if sought in spoken else next(inflected, []))


def _may_belong(word: str) -> bool:
    """Whether a word beside a name could be more of that name: not a number or a day."""
    return not any(char.isdigit() for char in word) and word not in TODAY_WORDS | YESTERDAY_WORDS | DAY_BEFORE_WORDS


def phrases(spoken: str, text: str) -> list[str]:
    """The spoken name with the words beside it, each of which could be the longer name of another thing."""
    name, found = in_order(spoken), []

    def places(parts: list[str]) -> list[tuple[list[str], int]]:
        return [(words, start) for words, start in _runs(parts, len(name)) if words[start:start + len(name)] == name]

    for words, start in places(PAUSE.split(text)) or places([text]):
        end = start + len(name)
        before = list(takewhile(_may_belong, reversed(words[:start])))[:1]
        after = list(takewhile(_may_belong, words[end:]))[:NEARBY]
        found += [[*before, *name]] * bool(before) + [[*name, *after[:count]] for count in range(1, len(after) + 1)]
    return list(dict.fromkeys(map(" ".join, found)))
