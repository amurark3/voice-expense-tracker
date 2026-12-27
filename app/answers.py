"""Answers a question about past spending. Code adds up and fills the templates."""
from collections import Counter
from datetime import date

from app.chat_numbers import spending
from app.equivalents import names_at_once
from app.i18n import category_label, strings
from app.interpret import Lookup
from app.items import names_for
from app.period import period
from app.rules import CATEGORIES
from app.store import Entry
from app.wording import fit, money, plain, sentence

MAX_NAMED = 3
LONGEST_NAMED = 36
Names = dict[str, str]  # a name as it was said -> as it is shown in the language of the page


def _asked_about(sarvam, store, list_id: int, entries: list[Entry], lookup: Lookup, language: str) -> list[Entry]:
    in_category = [e for e in entries if lookup.category in (None, e.category)]
    if lookup.item is None:
        return in_category
    items = [e.item for e in in_category]
    shown = store.shown_names(list_id, language, list(dict.fromkeys(items))) if items else {}
    counted = names_for(sarvam, lookup.item, items, shown)
    return [e for e in in_category if plain(e.item) in counted]


def _filters(lookup: Lookup, words: dict[str, str], names: Names) -> list[str]:
    """What the question was narrowed to, as the answer has to name it."""
    label = category_label(lookup.category, words) if lookup.category else None
    return [name for name in (names.get(lookup.item, lookup.item), label) if name]


def _joined(filters: list[str]) -> str:
    return filters[0] if len(filters) == 1 else f"{filters[0]} ({filters[1]})"


def _by_item(entries: list[Entry]) -> list[tuple[str, int]]:
    """Each item with what it cost in all, biggest first."""
    names, sums = {}, Counter()
    for entry in entries:
        key = plain(entry.item)
        names[key] = entry.item
        sums[key] += entry.amount_paise
    return [(names[key], paise) for key, paise in sums.most_common()]


def _biggest(entries: list[Entry], words: dict[str, str], names: Names) -> str:
    items = _by_item(entries)
    shown = [names.get(name, name) for name, _ in items[:2]]
    if len(items) == 1:
        return sentence(words["all_on"], what=shown[0])
    (said, paise), (said2, paise2) = items[:2]
    # Shown alike, only the words that were said tell them apart.
    item, item2 = (said, said2) if plain(shown[0]) == plain(shown[1]) else shown
    return sentence(words["answer_top"], {"amount": money(paise), "amount2": money(paise2)}, item=item, item2=item2)


def _short(name: str) -> str:
    return name if len(name) <= LONGEST_NAMED else f"{name[:LONGEST_NAMED - 1].rstrip()}…"


def _counted(entries: list[Entry], item: str | None, words: dict[str, str], shown: Names) -> list[str]:
    """Names what was added up, so that a missed or a wrongly included item is noticed."""
    if item is None:
        return []
    # By what is read or heard: two names that are shown alike are not told apart, nor from the one asked about.
    listed = {plain(text): text for text in (shown.get(name, name) for name, _ in _by_item(entries))}
    names = [text for key, text in listed.items() if key not in (plain(item), plain(shown.get(item, item)))]
    if not names:
        return []
    key = "answer_counted" if len(names) <= MAX_NAMED else "answer_counted_more"
    return [sentence(words[key], names=", ".join(map(_short, names[:MAX_NAMED])))]


def _sentences(entries: list[Entry], when: str, lookup: Lookup, words: dict[str, str],
               names: Names) -> list[str]:
    filters = _filters(lookup, words, names)
    total = {"total": money(sum(e.amount_paise for e in entries))}
    # A filter the model missed must be noticeable, so "everything" is said out loud.
    if not filters:
        return [sentence(words["spent_all"], total, period=when, what=words["everything"]), _biggest(entries, words, names)]
    first = sentence(words["spent_on"], total, period=when, what=_joined(filters))
    count = [sentence(words["answer_count"], {"count": str(len(entries))})] if len(entries) > 1 else []
    return [first, *count, *_counted(entries, lookup.item, words, names)]


def _to_name(entries: list[Entry], lookup: Lookup) -> list[str]:
    """The names an answer may use, besides the app's own categories."""
    asked = [lookup.item, lookup.category if lookup.category not in CATEGORIES else None]
    return list(dict.fromkeys([*filter(None, asked), *(name for name, _ in _by_item(entries))]))


def _names(sarvam, store, list_id: int, language: str, wanted: list[str], may_ask: bool) -> Names:
    # Only the first ones can be in the answer, and only they are worth waiting for.
    return names_at_once(sarvam, store, list_id, language, wanted, MAX_NAMED + 2 if may_ask else 0)


def answer(sarvam, store, list_id: int, lookup: Lookup, language: str, today: date, may_ask: bool = True,
           details=None) -> str:
    """may_ask: whether there is time to ask how names are shown in this language."""
    entries = _asked_about(sarvam, store, list_id, store.entries_between(list_id, lookup.start, lookup.end), lookup,
                           language)
    if details is not None:
        details["spent"] = spending(lookup, entries)
        details["references"] = [[e.id, e.version] for e in entries[:3]]
    names = _names(sarvam, store, list_id, language, _to_name(entries, lookup), may_ask)
    words = strings(language, names)
    when = period(lookup.start, lookup.end, today, words)
    if not entries:
        filters = _filters(lookup, words, names)
        if filters:
            return sentence(words["nothing_found_for"], period=when, what=_joined(filters))
        return sentence(words["nothing_found"], period=when)
    return fit(_sentences(entries, when, lookup, words, names))
