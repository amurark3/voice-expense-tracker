"""The name the person gave to the thing they want changed or removed, checked against what was said."""
import unicodedata

from app.number_words import number_words
from app.speech import NOT_WORDS, in_order, is_day

# In Malayalam a name may end in one of these, which its other forms do not keep.
CHILLU = "ൺൻർൽൾൿ"
MIN_STEM = 2
# "vegetable" is said for "vegetables", but "the" is not "theatre".
MIN_SHORT, MAX_ENDING = 3, 2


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
    words, whole = in_order(text), "".join(sought)
    spoken = _runs(words, len(sought))
    if sought in spoken:
        return " ".join(sought)
    # The same name may be written as one word or as two.
    split = [run for length in (len(sought) - 1, len(sought) + 1) if length for run in _runs(words, length)]
    forms = ([run for run in split if "".join(run) == whole] + [run for run in spoken if _is_form(run, sought)]
             + [run for run in split if len(run) < len(sought) and _is_form(["".join(run)], [whole])])
    return " ".join(next(iter(forms), []))


def is_named(name: str, text: str) -> bool:
    """Whether the text has the name in any form: with an ending, or without the one that the name has."""
    sought = in_order(name)

    def shorter(word: str, part: str) -> bool:
        return word == part or len(word) >= MIN_SHORT and 0 < len(part) - len(word) <= MAX_ENDING and part.startswith(word)

    return bool(find_name(name, text)) or bool(sought) and any(
        all(map(shorter, words, sought)) for words in _runs(in_order(text), len(sought)))


def same_words(name: str, given: str) -> bool:
    """Whether both have the same letters, however they are divided into words."""
    return "".join(in_order(name)) == "".join(in_order(given))


def closeness(name: str, given: str) -> int:
    """2 when both have the same words, 1 when one has other endings, and otherwise 0."""
    one, other = in_order(name), in_order(given)
    if not one or not other:
        return 0
    return 2 if same_words(name, given) else int(_is_form(one, other) or _is_form(other, one))


def _other_words(name: str, text: str) -> set[str]:
    """The words beside this name, numbers and days."""
    words, sought = in_order(text), in_order(name)
    start = next((n for n in range(len(words)) if words[n:n + len(sought)] == sought), len(words))
    rest = [*words[:start], *words[start + len(sought):]]
    numbers = number_words(text)
    return {word for word in rest if word not in numbers and not is_day(word) and not next(filter(str.isalnum, word), "").isdigit()}


def without(names: list[str], text: str) -> str:
    """The text without these names, so that a day in the name of a thing is not taken for a day."""
    words = in_order(text)
    for name in filter(None, (in_order(find_name(name, text)) for name in names)):
        while name in (runs := _runs(words, len(name))):
            start = runs.index(name)
            words = [*words[:start], *words[start + len(name):]]
    return " ".join(words)


def says_more(name: str, text: str) -> bool:
    """Whether the text has another word than this name, numbers and days, which could make it another thing."""
    return bool(_other_words(name, text))


def only_corrects(name: str, text: str) -> bool:
    """Whether it says no more than this name and prices with a "not" between them."""
    return _other_words(name, text) <= NOT_WORDS
