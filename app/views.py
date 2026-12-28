"""The JSON the page receives."""
from datetime import date, timedelta

from app.habits import page as habits_page
from app.recording import REACH, Result
from app.rules import week_start
from app.store import Change, Entry


def ok(data) -> dict:
    return {"success": True, "data": data, "error": None}


def entry_view(entry: Entry | None) -> dict | None:
    return entry and {"id": entry.id, "item": entry.item, "amount": entry.amount_paise / 100,
                      "category": entry.category, "date": entry.day.isoformat()}


def changes_view(batch_id: int | None, changes) -> dict:
    return {"batch_id": batch_id,
            "changes": [{"before": entry_view(c.before), "after": entry_view(c.after)} for c in changes]}


def result_view(result: Result) -> dict:
    cards = {}
    if result.habit:
        cards["habit"] = result.habit
    if result.attempt:
        cards["try"] = result.attempt
    return {**cards, "kind": result.kind, "transcript": result.transcript, "question": result.question,
            "answer": result.answer, **changes_view(result.batch_id, result.changes)}


def names_view(language: str | None, shown: dict[str, str]) -> dict:
    """How names are shown in one language. The page shows any other name as it was said."""
    return {"language": language, "shown": shown}


def _by_category(entries: list[Entry]) -> list[dict]:
    sums = {c: sum(e.amount_paise for e in entries if e.category == c) for c in {e.category for e in entries}}
    # Equal amounts go by name, so that the order does not jump about.
    return [{"category": c, "amount": sums[c] / 100} for c in sorted(sums, key=lambda c: (-sums[c], c))]


def weeks_view(entries: list[Entry], today: date) -> dict:
    """The weeks of this month from Monday to Sunday, and at least the last one. Those before the first entry are left out.
    "number" counts them in this month, and is 0 for the last week of the month before.
    "before" is what last week had come to by the same weekday, since a Monday cannot stand against seven days."""
    monday, week = week_start(today), timedelta(7)
    first = week_start(today.replace(day=1))
    start, found = min(first, monday - week), []
    while start <= monday:
        amount = sum(e.amount_paise for e in entries if start <= e.day < start + week)
        if found or amount:
            found.append({"number": (start - first).days // 7 + 1, "start": start.isoformat(), "amount": amount / 100})
        start += week
    before = sum(e.amount_paise for e in entries if monday - week <= e.day <= today - week)
    return {"weeks": found, "before": before / 100}


def week_view(store, list_id: int | None, language: str | None, question: str | None, today: date) -> tuple:
    monday = week_start(today)
    known = list_id is not None
    since = min(today - REACH, monday)
    pots, recent, tries, prefs = store.week_data(list_id, today - timedelta(99), today) if known else ([], [], [], {})
    entries = [e for e in recent if e.day >= since]
    customs, names = store.vocabulary(list_id, language, since) if known else ([], {})
    week = [e for e in entries if e.day >= monday]
    habits = {"habits": habits_page(recent, pots, today, language, tries, prefs)} if known else {}
    # Someone back after months must see that the old book is still there.
    away = known and not any((today-e.day).days < 28 for e in recent)
    return pots, [e for e in recent if (today-e.day).days < 30], {**habits, "language": language, "today": today.isoformat(),
            **({"last_expense": store.last_day(list_id, today)} if away else {}),
            "total": sum(e.amount_paise for e in week) / 100, "categories": _by_category(week),
            **weeks_view(recent, today),
            "entries": [entry_view(e) for e in entries],
            "customs": customs, "question": question, "names": names_view(language, names)}
