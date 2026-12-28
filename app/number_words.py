"""Reads amounts that were said in words, such as "do sau saath" or "എഴുപത്തഞ്ച്".

What it cannot read stays unread, and then Prism is asked, as before."""
import re
from dataclasses import dataclass
from functools import lru_cache

from app.letters import block_of, latin, single, sounds
from app.number_names import ENGLISH, ENGLISH_TENS, FRACTIONS, HUNDREDS, NORTH, NORTH_ENDINGS, SOUTH, SOUTH_ENDINGS
from app.speech import SCALE, in_order

SCRIPTS = {0x0900: ("hi", "mr"), 0x0980: ("bn",), 0x0A00: ("pa",), 0x0A80: ("gu",), 0x0B00: ("od",), 0x0B80: ("ta",),
           0x0C00: ("te",), 0x0C80: ("kn",), 0x0D00: ("ml",)}
SMALLEST = 10  # smaller ones are also everyday words: "do" is two and give, "che" is six and is
BREAK = re.compile(r"(?<!\d)[,.]|[,.](?!\d)|[;:!?।॥|\n]+")
ONLY_DIGITS = re.compile(r"\d+(?:\.\d+)?")
_DIGITS = {name: value for value, name in enumerate("zero one two three four five six seven eight nine".split())}
# A part of a number: what it does, and with how much.
Part = tuple[str, float]


@dataclass(frozen=True)
class Read:
    """An amount said in words, with the words it was read from."""
    paise: int
    words: tuple[str, ...]


def _forms(listed: str) -> list[str]:
    return listed.split("/")


def _keys(form: str) -> tuple[str, str]:
    """How the word looks in its own script, where a short "a" is not written, and in Latin letters."""
    own = re.sub(r"(?<!^)(?<!a)a(?![aiu])", "", form.replace("sh", "s")).replace("aa", "a")
    own = own.translate(str.maketrans("SIUNL", "siunl"))
    return _nasal(single(own)), _nasal(latin(form.lower()))


def _nasal(word: str) -> str:
    """The dot for a nasal sounds like "m" before "p" and "b"."""
    return re.sub(r"n(?=[pb])", "m", word)


def _add(table: dict[str, Part], forms: str, part: Part, own: bool) -> None:
    for form in _forms(forms):
        table.setdefault(_keys(form)[0 if own else 1], part)


@lru_cache(maxsize=None)
def _north(language: str, own: bool) -> tuple[dict[str, Part], dict[str, Part]]:
    """The words of a northern language, and those for hundred, which may be joined to the number before."""
    table: dict[str, Part] = {}
    whole, more = FRACTIONS[language]
    for forms, value in whole.items():
        _add(table, forms, ("number", value), own)
    for forms, value in more.items():
        _add(table, forms, ("more", value), own)
    for value, forms in enumerate(NORTH[language].split()):
        if value and forms != "-":
            _add(table, forms, ("number", value), own)
    alone, after = HUNDREDS[language]
    joined: dict[str, Part] = {}
    _add(joined, after, ("hundred", 100), own)
    _add(table, alone, ("hundred", 100), own)
    if not own:
        table.pop("so", None)  # in Latin letters it is the English "so"
    if language == "gu":
        _add(table, "baso/basso", ("number", 200), own)
    return table, joined


@lru_cache(maxsize=None)
def _english() -> dict[str, Part]:
    table = {name: ("number", value) for value, name in enumerate(ENGLISH.split()) if value}
    tens = {name: ("number", 30 + 10 * n) for n, names in enumerate(ENGLISH_TENS.split()) for name in _forms(names)}
    return {**table, **tens, "hundred": ("hundred", 100)}


@lru_cache(maxsize=None)
def _south(language: str) -> list[tuple[str, Part]]:
    """The parts of the numbers of a southern language, longest first. A last vowel goes when another part follows,
    which "~" marks, and in Malayalam also at the end."""
    parts, cut = {}, "" if language == "ml" else "~"
    for value, forms in SOUTH[language].items():
        for form in forms.split():
            kind = "thousand" if value == 1000 else "hundred" if value == 100 else "number"
            parts.setdefault(form, (kind, value))
            if form[-1] in "uia" and len(form) > (3 if cut else 2):
                parts.setdefault(form[:-1] + cut, (kind, value))
    return sorted(parts.items(), key=lambda one: -len(one[0]))


def south(word: str) -> str:
    """A word of a southern language, in one spelling. Voiced and unvoiced letters are written alike there."""
    if any(map(block_of, word)):
        word = "".join(sound or "a" for sound in sounds(word.replace("റ്റ", "ട്ട"))).lower()
    else:
        word = latin(word)
    word = re.sub(r"(?<=[ptkbdgcj])h", "", word).replace("zh", "l").replace("jh", "l")
    return _nasal(single(word.translate(str.maketrans("bdgj", "ptkc"))))


def _pieces(rest: str, language: str) -> list[Part] | None:
    """The parts that a joined word is made of, perhaps with an ending."""
    if not rest or rest in ("u", "i", "a") or rest in SOUTH_ENDINGS[language].split():
        return []
    for form, part in _south(language):
        joins, form = form.endswith("~"), form.rstrip("~")
        if rest.startswith(form):
            left = rest[len(form):]
            for cut in (0, 1, 2):
                more = _pieces(left[cut:], language) if set(left[:cut]) <= set("iuya") else None
                if more or more is not None and not joins:
                    return [part, *more]
    return None


@lru_cache(maxsize=4096)
def _parts(word: str, language: str) -> tuple[Part, ...]:
    """What a word says of a number, or nothing."""
    if ONLY_DIGITS.fullmatch(word):
        return (("digits", float(word)),)
    if word in SCALE and word != "k":
        return (("scale", SCALE[word]),)
    own = any(map(block_of, word))
    if language == "en":
        return tuple(filter(None, [_english().get(word)]))
    if own and language not in SCRIPTS.get(next(filter(None, map(block_of, word))), ()):
        return ()
    if language in SOUTH:
        return tuple(_pieces(south(word), language) or ())
    return _northern(word, language, own)


def _northern(word: str, language: str, own: bool) -> tuple[Part, ...]:
    key = _nasal(single("".join(sounds(word))) if own else latin(word))
    table, joined = _north(language, own)
    endings = ["", *sorted({_keys(ending)[0 if own else 1] for ending in NORTH_ENDINGS.split()} - {""})] if own else [""]
    for ending in endings:
        base = key[:len(key) - len(ending)] if key.endswith(ending) else ""
        if base in table:
            return (table[base],)
        for hundred, part in joined.items():
            first = base[:-len(hundred)] if base.endswith(hundred) else ""
            for more in ("", *(form for form, (kind, _) in table.items() if kind == "more")):
                if first.startswith(more) and first[len(more):] in table and table[first[len(more):]][0] == "number":
                    return (*([table[more]] if more else []), table[first[len(more):]], part)
        if base and base in joined and not ending:
            return (("after", 100),)
    return ()


def _numbers(parts: list[Part], pairs: bool) -> list[float]:
    """The numbers that these parts make up, one after the other. pairs: "two fifty" is 250."""
    done, total, now, more = [], 0.0, None, 0.0

    def end() -> None:
        nonlocal total, now
        if total or now:
            done.append(total + (now or 0))
        total, now = 0.0, None

    for kind, value in parts:
        if kind == "more":
            if now and now % 100:
                end()
            more = value
        elif kind in ("number", "digits"):
            value, more = value + more * (100 if value >= 100 else 1), 0.0
            if value >= 100 and now or now and now % 100 and not (value < 10 and now % 10 == 0 and now % 100 > 10):
                if pairs and now < 100 and 10 <= value < 100 and not total:
                    now = now * 100 + value
                    continue
                end()
            now = (now or 0) + value
        elif kind in ("hundred", "after") and (kind == "hundred" or now):
            if now and now >= 100:
                end()
            now, more = (now or 1 + more) * 100, 0.0
        elif kind in ("scale", "thousand"):
            total, now, more = total + (now or 1 + more) * value, None, 0.0
    end()
    return done


def _digit_by_digit(words: list[str]) -> tuple[list[Read], list[str]]:
    """English prices said one digit after the other: "two nine zero" is 290. And the words that are left."""
    found, rest, run = [], [], []
    for word in [*words, ""]:
        if word in _DIGITS:
            run.append(word)
            continue
        if 3 <= len(run) <= 6 and run[0] != "zero":
            # In "make the latest one two nine zero" the first "one" may be no digit.
            for said in ([run, run[1:]] if run[0] == "one" and len(run) > 3 and run[1] != "zero" else [run]):
                found.append(Read(int("".join(str(_DIGITS[one]) for one in said)) * 100, tuple(said)))
        else:
            rest += run
        rest, run = [*rest, word], []
    return found, rest[:-1]


def _clause(words: list[str], language: str) -> list[Read]:
    found, run = _digit_by_digit(words) if language == "en" else ([], words)
    words, run = run, []
    for word in [*words, ""]:
        parts = _parts(word, language) if word else ()
        if parts:
            run = [*run, (word, parts)]
            continue
        if word == "and" and run and run[-1][1][-1][0] == "hundred":
            continue
        # Digits alone are read elsewhere.
        if any(kind not in ("digits", "scale") for _, parts in run for kind, _ in parts):
            said = tuple(word for word, _ in run)
            values = _numbers([part for _, parts in run for part in parts], language == "en")
            found += [Read(round(value * 100), said) for value in values if f"{value:g}" not in said]
        run = []
    return [read for read in found if read.paise >= SMALLEST * 100]


@lru_cache(maxsize=512)
def read_all(text: str) -> tuple[Read, ...]:
    """Every reading of the numbers said in words. In each clause the language that knows the most of its words counts."""
    found = []
    for words in map(in_order, BREAK.split(text)):
        readings = [_clause(words, language) for language in (*NORTH, *SOUTH, "en")]
        known = [len({word for read in reading for word in read.words}) for reading in readings]
        found += [read for reading, count in zip(readings, known) if count == max(known) for read in reading]
    return tuple(dict.fromkeys(found))


def said_in_words(texts: list[str]) -> set[int]:
    """The amounts said in words, in paise."""
    return {read.paise for text in texts for read in read_all(text)}


def number_words(text: str) -> set[str]:
    """The words that belong to an amount and to nothing else."""
    return {word for read in read_all(text) if read.paise >= 2000 for word in read.words}
