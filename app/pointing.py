"""Which entry is meant when a message names no thing: "the last one", "yesterday's", "the 40 rupee one"."""
from app.letters import latin, spellings
from app.speech import in_order

# How the words for the last one, or for what was only just said, begin.
_LAST = tuple(in_order(
    "पिछल आखिर आख़िर अंतिम शेवट শেষ கடைசி చివరి ఆఖరి ಕೊನೆಯ അവസാന છેલ્લ ਆਖਰੀ ਆਖ਼ਰੀ ਪਿਛਲ ଶେଷ"))
_JUST_NOW = tuple(in_order(
    "अभी आत्ता এখনই এইমাত্র இப்போ இப்ப ఇప్పుడే ఇప్పుడు ಈಗ ഇപ്പോ ഇപ്പോൾ હમણાં ਹੁਣੇ ଏବେ"))
_ENGLISH = {"last", "latest", "newest", "recent", "just"}
_IN_LATIN = [spellings(word) for word in (
    "पिछला पिछली पिछले आखरी आखिरी शेवटचा शेवटची शेवटचे শেষ শেষের கடைசி చివరిది చివరి ಕೊನೆಯ ಕೊನೆಯದು അവസാനത്തെ છેલ્લો છેલ્લી છેલ્લું "
    "ਪਿਛਲੀ ଶେଷ अभी आत्ता இப்போ ఇప్పుడు ഇപ്പോ હમણાં ਹੁਣੇ ଏବେ").split()]
_SHORTEST = 4


def says_last(text: str) -> bool:
    """Whether a word says that the newest entry is meant. Prism then tells whether it is about nothing else."""
    words = in_order(text)
    return any(word in _ENGLISH or word.startswith(_LAST + _JUST_NOW)
               or word.isascii() and len(word) >= _SHORTEST and any(form.fullmatch(latin(word)) for form in _IN_LATIN)
               for word in words)
