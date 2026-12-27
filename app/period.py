"""Says a date range the way people do: yesterday, last week, 1 to 24 December."""
from calendar import monthrange
from datetime import date, timedelta

from app.rules import week_start


def month_end(day: date) -> date:
    return day.replace(day=monthrange(day.year, day.month)[1])


def _month(day: date, words: dict[str, str], with_year: bool) -> str:
    name = words[f"month_{day.month}"]
    return words["month_year"].format(month=name, year=day.year) if with_year else name


def _named(start: date, end: date, today: date) -> str | None:
    if start == end and today - end <= timedelta(1):
        return "period_today" if end == today else "period_yesterday"
    week, month = week_start(today), today.replace(day=1)
    last_month_end = month - timedelta(1)
    ranges = {"period_this_week": (week, today),
              "period_last_week": (week - timedelta(7), week - timedelta(1)),
              "period_this_month": (month, today),
              "period_last_month": (last_month_end.replace(day=1), last_month_end)}
    found = [key for key, dates in ranges.items() if dates == (start, end)]
    # When the month began this Monday, either name could look like a misunderstanding.
    return found[0] if len(found) == 1 else None


def period(start: date, end: date, today: date, words: dict[str, str]) -> str:
    key = _named(start, end, today)
    if key:
        return words[key]
    with_year = not start.year == end.year == today.year
    if (start.month, start.day, end.month, end.day) == (1, 1, 12, 31) and start.year == end.year:
        return words["period_year"].format(year=end.year)
    month = _month(end, words, with_year)
    if start == end:
        return words["period_day"].format(day=end.day, month=month)
    if (start.year, start.month) == (end.year, end.month):
        if start.day == 1 and (end + timedelta(1)).day == 1:
            if with_year:
                return words["period_month_year"].format(month=words[f"month_{end.month}"], year=end.year)
            return words["period_month"].format(month=month)
        return words["period_days"].format(first=start.day, last=end.day, month=month)
    first = words["date_short"].format(day=start.day, month=_month(start, words, with_year))
    last = words["date_short"].format(day=end.day, month=month)
    return words["period_range"].format(start=first, end=last)
