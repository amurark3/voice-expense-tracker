"""Words of the Indian scripts by their sound, so that a word written in one script is known in another."""
import re

# The Indian blocks of Unicode are laid out alike, so the place of a letter in its block tells its sound.
BLOCKS = range(0x0900, 0x0D80, 0x80)
_CONSONANTS = dict(zip(range(0x15, 0x3A), (
    "k kh g gh n c ch j jh n T Th D Dh n t th d dh n n p ph b bh m y r r l l zh v s s s h").split()))
_VOWELS = {0x05: "a", 0x06: "A", 0x07: "i", 0x08: "i", 0x09: "u", 0x0A: "u", 0x0B: "ri", 0x0D: "e", 0x0E: "e", 0x0F: "e",
           0x10: "ai", 0x11: "o", 0x12: "o", 0x13: "o", 0x14: "au"}
_SIGNS = {0x3E: "A", 0x3F: "i", 0x40: "i", 0x41: "u", 0x42: "u", 0x43: "ri", 0x45: "e", 0x46: "e", 0x47: "e", 0x48: "ai",
          0x49: "o", 0x4A: "o", 0x4B: "o", 0x4C: "au", 0x57: "au"}
_NASALS = {0x01: "n", 0x02: "n"}
_GURMUKHI_NASAL, _BENGALI_T = "\u0a70", "\u09ce"
_CHILLU = dict(zip("ൺൻർൽൾൿ", "nnrllk"))
_HALANT, _NUKTA, _TAMIL = 0x4D, 0x3C, 0x0B80
_WITH_DOT = {"ph": "f", "j": "j"}


def block_of(char: str) -> int | None:
    """Where the script of an Indian letter starts, or None for any other letter."""
    start = ord(char) // 0x80 * 0x80
    return start if start in BLOCKS else None


def sounds(word: str) -> list[str]:
    """The sounds of a word in an Indian script. "" stands for the short vowel that is not written."""
    found = []
    for char in word:
        place, start = ord(char) % 0x80, block_of(char)
        if char in _CHILLU:
            found = [*found, _CHILLU[char]]
        elif start is None:
            continue
        elif char == _GURMUKHI_NASAL or char == _BENGALI_T:
            found = [*found, "n" if char == _GURMUKHI_NASAL else "t"]
        elif place in _CONSONANTS:
            found = [*found, _CONSONANTS[place], ""]
        elif place in _SIGNS or place == _HALANT:
            sign = [] if place == _HALANT else [_SIGNS[place]]
            found = [*(found[:-1] if found and not found[-1] else found), *sign]
        elif place == _NUKTA and len(found) > 1:
            found = [*found[:-2], _WITH_DOT.get(found[-2], found[-2]), found[-1]]
        elif place in _VOWELS or place in _NASALS:
            found = [*found, _VOWELS.get(place) or _NASALS[place]]
    return found


def single(text: str) -> str:
    """Each doubled letter once: "kappa" and "kapa" sound the same."""
    return re.sub(r"([a-zA-Z]h|.)\1+", r"\1", text)


def latin(word: str) -> str:
    """One spelling for the many ways to write a sound in Latin letters."""
    for one, other in (("chh", "c"), ("ch", "c"), ("sh", "s"), ("ee", "i"), ("oo", "u"), ("w", "v"), ("z", "j")):
        word = word.replace(one, other)
    return single(word)


# How a sound may be written in Latin letters, once those are in one spelling.
_WRITTEN = {
    "": "[aoue]?", "a": "[aou]", "A": "a", "i": "(?:i|y|e)", "u": "[uo]", "e": "(?:e|ai|ay|i)", "ai": "(?:ai|ay|e|ei|y)",
    "o": "(?:o|au|u)", "au": "(?:au|o|ou|ov|av)", "ri": "r[iu]?", "k": "[kcq]", "g": "g", "c": "c", "ch": "c", "j": "j",
    "jh": "jh?", "gh": "gh?", "T": "t", "Th": "th?", "D": "(?:d|r)", "Dh": "(?:dh?|rh?)", "t": "th?", "d": "dh?", "dh": "dh?",
    "ph": "(?:ph|f)", "f": "(?:ph|f)", "b": "[bv]", "bh": "bh?", "y": "[yi]?", "zh": "(?:jh|l|j)", "v": "[vb]", "h": "h?",
    "n": "(?:ny|nj|ng|n|m)"}
# Tamil writes one letter for two sounds.
_IN_TAMIL = {"k": "(?:k|g|h)", "c": "[cs]", "T": "[td]", "t": "(?:t|d)h?", "p": "[pb]"}


def spellings(word: str) -> re.Pattern | None:
    """The ways to write a word of an Indian script in Latin letters, for the spelling that latin() gives."""
    start = next(filter(None, map(block_of, word)), None)
    if start is None:
        return None
    written = {**_WRITTEN, **_IN_TAMIL} if start == _TAMIL else _WRITTEN
    heard = sounds(word)
    parts = [sound for sound, after in zip(heard, [*heard[1:], None]) if sound != after]
    return re.compile("".join(written.get(sound, sound) for sound in parts))
