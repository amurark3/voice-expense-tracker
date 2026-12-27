"""Fills the sentence templates and compares names people typed or said."""
import re
import unicodedata

MAX_CHARS = 350
# Vowel signs are not letters to Python, so the Indian scripts are listed, without their full stops.
WORD = re.compile(r"(?:[^\W_]|[\u0900-\u0963\u0966-\u0dff])+")
# Signs that look like brackets. Other forms, such as the wide ones, are found by the bracket they stand for.
BRACKETS = set("<>[]‹›〈〉⟨⟩❮❯❰❱˂˃ᐸᐳ【】〔〕⟦⟧〚〛❲❳⦋⦌⁅⁆")
JOINERS = str.maketrans("", "", "\u200b\u200c\u200d")


def plain(text: str) -> str:
    """One spelling for names that look the same."""
    return unicodedata.normalize("NFC", text.translate(JOINERS)).casefold()


def _unspoken(char: str) -> bool:
    """Signs that could make a tag for the story voice, and pictures, which it might describe."""
    return (bool(BRACKETS & set(unicodedata.normalize("NFKD", char)))
            or unicodedata.category(char) in ("So", "Sk", "Cs") or "\ufe00" <= char <= "\ufe0f")


def untagged(name: str) -> str:
    """A name people chose, as the story voice may read it: on one line, or nothing if no word is left."""
    clean = " ".join("".join(" " if _unspoken(char) else char for char in name).split())
    return clean if any(map(str.isalnum, clean)) else ""


def units(text: str) -> int:
    """The length as many services count it, where a letter outside the basic plane counts as two."""
    return len(text.encode("utf-16-le", "surrogatepass")) // 2


def has_words(name: str, wanted: str) -> bool:
    """Whether the wanted words are in the name, whole and next to each other."""
    words, sought = WORD.findall(plain(name)), WORD.findall(plain(wanted))
    if not sought:
        return plain(name) == plain(wanted)
    return any(words[i:i + len(sought)] == sought for i in range(len(words)))


def money(paise: int) -> str:
    rupees, rest = divmod(paise, 100)
    return f"{rupees}.{rest:02d}" if rest else str(rupees)


def grouped_money(paise: int) -> str:
    return _grouped(money(paise), 4)


def _grouped(number: str, minimum=5) -> str:
    """Commas from 10,000 up, where bare digits get hard to read."""
    whole, dot, rest = number.partition(".")
    if len(whole) < minimum:
        return number
    head = re.sub(r"(?<=\d)(?=(?:\d\d)+$)", ",", whole[:-3])
    return f"{head},{whole[-3:]}{dot}{rest}"


def sentence(template: str, numbers: dict[str, str] | None = None, **names: str) -> str:
    text = template.format(**{key: _grouped(value) for key, value in (numbers or {}).items()}, **names)
    return text[:1].upper() + text[1:]


def fit(sentences: list[str], longest: int = MAX_CHARS) -> str:
    """As many whole sentences as the length allows, always including the first."""
    text = sentences[0]
    for extra in sentences[1:]:
        if units(f"{text} {extra}") > longest:
            break
        text = f"{text} {extra}"
    return text
