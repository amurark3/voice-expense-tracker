"""One month of a list: what it added up to, by day and by category, and how that compares with the month before."""
from calendar import monthrange
from datetime import date, timedelta

from app.money_month import report, window
from app.month_compare import compare, peak
from app.rules import CATEGORIES, InvalidAction
from app.views import entry_view, names_view

LISTED = 500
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


def month_view(store, list_id: int, asked: str | None, today: date, language: str) -> dict:
    first = _first_day(asked, today)
    before, end = _month_before(first), min(_month_end(first), today)
    found = store.month(list_id, (first, end), before, LISTED + 1)
    names = {*(e.item for e in found.entries[:LISTED]), *(c for c in found.categories if c not in CATEGORIES)}
    last_month = today.replace(day=1) - timedelta(1)
    shown = window(first, today)
    oldest, money, spent = report(store, list_id, (first, end), (min(shown[0], before[0]), shown[1]), today, found.earliest)
    against = compare(found, spent, before, (end.day, first == today.replace(day=1)))
    names |= {one["category"] for one in ((against or {}).get("rise"), (against or {}).get("fall"))
              if one and one["category"] not in CATEGORIES}
    return {"month": _name(first), "today": today.isoformat(), "total": sum(found.days.values()) / 100,
            "days": [{"date": day, "amount": found.days[day] / 100} for day in sorted(found.days)],
            # Equal amounts go by name, as in the week.
            "categories": [{"category": c, "amount": found.categories[c] / 100}
                           for c in sorted(found.categories, key=lambda c: (-found.categories[c], c))],
            "entries": [entry_view(e) for e in found.entries[:LISTED]], "more": len(found.entries) > LISTED,
            "compare": against, "peak": peak(found.days, spent),
            # The month before this one is always open, so that a new visitor can fill it in.
            "first": _name(min(oldest or last_month, last_month)), "last": _name(today), "money": money,
            "names": names_view(language, store.shown_names(list_id, language, sorted(names)))}
