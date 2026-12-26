"""One month of a list: what it added up to, by day and by category, and how that compares with the month before."""
from calendar import monthrange
from datetime import date, timedelta

from app.rules import InvalidAction
from app.views import entry_view

LISTED = 500
STARTED_BY = 3  # the day of a month by which someone's first expense must be there, or that month is only a part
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


def _days_before(first: date, today: date) -> tuple[date, date]:
    """The month before: all of it, or up to the same day while this month still runs."""
    if first == date.min:
        return NEVER
    end = first - timedelta(1)
    if first == today.replace(day=1):
        end = end.replace(day=min(end.day, today.day))
    return end.replace(day=1), end


def _before(found, compared: tuple[date, date]) -> float | None:
    """What was spent in the days compared with. None without any, or when the person began part-way through that month."""
    if found.before is None or found.earliest > compared[0].replace(day=STARTED_BY):
        return None
    return found.before / 100


def month_view(store, list_id: int, asked: str | None, today: date) -> dict:
    first = _first_day(asked, today)
    compared = _days_before(first, today)
    found = store.month(list_id, (first, min(_month_end(first), today)), compared, LISTED + 1)
    last_month = today.replace(day=1) - timedelta(1)
    return {"month": _name(first), "today": today.isoformat(), "total": sum(found.days.values()) / 100,
            "days": [{"date": day, "amount": found.days[day] / 100} for day in sorted(found.days)],
            # Equal amounts go by name, as in the week.
            "categories": [{"category": c, "amount": found.categories[c] / 100}
                           for c in sorted(found.categories, key=lambda c: (-found.categories[c], c))],
            "entries": [entry_view(e) for e in found.entries[:LISTED]], "more": len(found.entries) > LISTED,
            "previous": _before(found, compared),
            # The month before this one is always open, so that a new visitor can fill it in.
            "first": _name(min(found.earliest or last_month, last_month)), "last": _name(today)}
