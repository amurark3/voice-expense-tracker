"""The 11 languages offered, and every text shown or spoken in them."""
import json
from functools import lru_cache
from pathlib import Path
from string import Formatter

FOLDER = Path(__file__).parent / "static" / "i18n"
LANGUAGES = {
    "hi-IN": "हिन्दी", "bn-IN": "বাংলা", "ta-IN": "தமிழ்", "te-IN": "తెలుగు", "mr-IN": "मराठी",
    "gu-IN": "ગુજરાતી", "kn-IN": "ಕನ್ನಡ", "ml-IN": "മലയാളം", "pa-IN": "ਪੰਜਾਬੀ", "od-IN": "ଓଡ଼ିଆ",
    "en-IN": "English"}


@lru_cache(maxsize=None)
def _load(code: str) -> dict[str, str]:
    return json.loads((FOLDER / f"{code}.json").read_text(encoding="utf-8"))


def strings(code: str, names: dict[str, str] | None = None) -> dict[str, str]:
    """names: how the categories people made up are shown in this language."""
    if code not in LANGUAGES:
        raise KeyError(code)
    return {**{f"cat_{name}": shown for name, shown in (names or {}).items()}, **_load(code)}


def placeholders(template: str) -> list[str]:
    """The names to fill in, in the order they appear."""
    return [name for _, name, _, _ in Formatter().parse(template) if name is not None]


def category_label(key: str, words: dict[str, str]) -> str:
    """A category the user made up is shown as they said it, unless the words hold its form in this language."""
    return words.get(f"cat_{key}", key)
