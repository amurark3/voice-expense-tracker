"""Finds which of a person's item names mean the thing they asked about."""
from collections import Counter

from app.instructions import SURE, item_questions
from app.sarvam import SarvamUnavailable
from app.wording import has_words, plain

MAX_NAMES = 80


def _same(sarvam, wanted: str, names: list[str]) -> set[str]:
    questions = item_questions(names)
    try:
        chances = sarvam.decide({"asked": wanted}, questions)
    except SarvamUnavailable:
        # The whole-word match still gives an answer, which names what it counted.
        return set()
    return {name for key, name in zip(questions, names) if chances[key] >= SURE}


def names_for(sarvam, wanted: str, items: list[str], shown: dict[str, str] | None = None) -> set[str]:
    """The items, in their plain() form, that count as the wanted one. shown: how the page shows them."""
    said, forms = {plain(item): item for item in items}, shown or {}
    matching = {plain(item) for item in items if has_words(item, wanted) or has_words(forms.get(item, item), wanted)}
    unclear = [key for key, _ in Counter(map(plain, items)).most_common() if key not in matching][:MAX_NAMES]
    if not unclear:
        return matching
    return matching | set(map(plain, _same(sarvam, wanted, [said[key] for key in unclear])))
