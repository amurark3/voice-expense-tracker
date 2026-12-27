"""One month of a list: what it added up to, by day and by category, and how that compares with the month before."""
from calendar import monthrange
from datetime import date, timedelta

from app.money_month import report
from app.rules import CATEGORIES, InvalidAction
from app.views import entry_view, names_view

LISTED = 500
STARTED_BY = 3  # the day of a month by which someone's first expense must be there, or that month is only a part
PARTS = {0, 1, 2, 3}  # of a month: three weeks, and the days from the 22nd on
NEVER = (date.max, date.min)  # a range without days


def _name(day: date) -> str:
    return day.isoformat()[:7]


def _month_end(first: date) -> date:
    return first.replace(day=monthrange(first.year, first.month)[1])


def _first_day(asked: str | None, today: date) -> date:
    if asked is None:
        return today.replace(day=1)
    try:
        first = date.fromisoformat(f"{asked}-01")
    except ValueError:
        raise InvalidAction("month") from None
    if first > today:
        raise InvalidAction("future month")
    return first


def _month_before(first: date) -> tuple[date, date]:
    if first == date.min:
        return NEVER
    end = first - timedelta(1)
    return end.replace(day=1), end


def _kept_throughout(found, start: date) -> bool:
    """Whether a month has expenses from its first days on and in every part. A gap may be spending not written down."""
    parts = {min((date.fromisoformat(day).day - 1) // 7, 3) for day in found.before}
    return parts == PARTS and found.earliest <= start.replace(day=STARTED_BY)


def _before(found, start: date, first: date, today: date) -> float | None:
    """What the month before came to, up to the same day while this month still runs. None when it cannot be compared."""
    if not _kept_throughout(found, start):
        return None
    running = first == today.replace(day=1)
    amounts = [paise for day, paise in found.before.items()
               if not running or date.fromisoformat(day).day <= today.day]
    return sum(amounts) / 100 if amounts else None


def month_view(store, list_id: int, asked: str | None, today: date, language: str) -> dict:
    first = _first_day(asked, today)
    before = _month_before(first)
    found = store.month(list_id, (first, min(_month_end(first), today)), before, LISTED + 1)
    names = {*(e.item for e in found.entries[:LISTED]), *(c for c in found.categories if c not in CATEGORIES)}
    last_month = today.replace(day=1) - timedelta(1)
    return {"month": _name(first), "today": today.isoformat(), "total": sum(found.days.values()) / 100,
            "days": [{"date": day, "amount": found.days[day] / 100} for day in sorted(found.days)],
            # Equal amounts go by name, as in the week.
            "categories": [{"category": c, "amount": found.categories[c] / 100}
                           for c in sorted(found.categories, key=lambda c: (-found.categories[c], c))],
            "entries": [entry_view(e) for e in found.entries[:LISTED]], "more": len(found.entries) > LISTED,
            "previous": _before(found, before[0], first, today),
            # The month before this one is always open, so that a new visitor can fill it in.
            "last": _name(today), **report(store, list_id, first, min(_month_end(first), today), today,
                                           _name(min(found.earliest or last_month, last_month))),
            "names": names_view(language, store.shown_names(list_id, language, sorted(names)))}
