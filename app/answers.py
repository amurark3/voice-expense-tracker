"""Answers a question about past spending. Code adds up; the model only words it."""
from app.i18n import category_label, strings
from app.interpret import Lookup
from app.period import period
from app.store import Entry
from app.wording import Draft, Line, fit, line, money, plain, say


def _matches(entry: Entry, lookup: Lookup) -> bool:
    return (lookup.category in (None, entry.category)
            and (lookup.item is None or plain(lookup.item) in plain(entry.item)))


def _filters(lookup: Lookup, words: dict[str, str]) -> list[str]:
    """What the question was narrowed to, as the answer has to name it."""
    label = category_label(lookup.category, words) if lookup.category else None
    return [name for name in (lookup.item, label) if name]


def _joined(filters: list[str]) -> str:
    return filters[0] if len(filters) == 1 else f"{filters[0]} ({filters[1]})"


def _by_item(entries: list[Entry]) -> list[tuple[str, int]]:
    """Each item with what it cost in all, biggest first."""
    names = {plain(e.item): e.item for e in entries}
    sums = {key: sum(e.amount_paise for e in entries if plain(e.item) == key) for key in names}
    return [(names[key], sums[key]) for key in sorted(sums, key=sums.get, reverse=True)]


def _biggest(entries: list[Entry], words: dict[str, str]) -> Line:
    items = _by_item(entries)
    if len(items) == 1:
        return line(words["all_on"], what=items[0][0])
    (item, paise), (item2, paise2) = items[:2]
    return line(words["answer_top"], {"amount": money(paise), "amount2": money(paise2)}, item=item, item2=item2)


def _lines(entries: list[Entry], when: str, filters: list[str], words: dict[str, str]) -> list[Line]:
    total = {"total": money(sum(e.amount_paise for e in entries))}
    if not filters:
        return [line(words["spent_all"], total, period=when, what=words["everything"]), _biggest(entries, words)]
    first = line(words["spent_on"], total, period=when, what=_joined(filters))
    count = [line(words["answer_count"], {"count": str(len(entries))})] if len(entries) > 1 else []
    return [first, *count]


def answer(sarvam, store, list_id: int, lookup: Lookup, language: str, today) -> str:
    words = strings(language)
    when = period(lookup.start, lookup.end, today, words)
    filters = _filters(lookup, words)
    entries = [e for e in store.entries_between(list_id, lookup.start, lookup.end) if _matches(e, lookup)]
    if not entries:
        if filters:
            return line(words["nothing_found_for"], period=when, what=_joined(filters)).text
        return line(words["nothing_found"], period=when).text
    # A dropped filter must be noticeable, so the answer says what was counted, even when that is everything.
    must_say = (when, *(filters or [words["everything"]]))
    return say(sarvam, Draft(fit(_lines(entries, when, filters, words)), must_say), language)
