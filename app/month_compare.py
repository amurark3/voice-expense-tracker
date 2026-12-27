"""One month beside the one before it, in whole paise. Only a month that was kept throughout is compared with."""
from collections import Counter
from datetime import date

STARTED_BY = 3  # the day of a month by which someone's first expense must be there, or that month is only a part
PARTS = {0, 1, 2, 3}  # of a month: three weeks, and the days from the 22nd on


def _day(day: str) -> int:
    return int(day[-2:])


def _kept_throughout(found, start: date) -> bool:
    """Whether a month has expenses from its first days on and in every part. A gap may be spending not written down."""
    parts = {min((_day(day) - 1) // 7, 3) for day in found.before}
    return parts == PARTS and found.earliest <= start.replace(day=STARTED_BY)


def _adding_up(days: dict[str, int], length: int) -> list[int]:
    """What was spent until the end of each day."""
    each = {_day(day): paise for day, paise in days.items()}
    sums = [0]
    for number in range(1, length + 1):
        sums.append(sums[-1] + each.get(number, 0))
    return sums[1:]


def _ahead_since(now: list[int], then: list[int]) -> int | None:
    """The first day of the unbroken run, up to the last day, on which more was spent than in the month before."""
    since = None
    for number in range(len(now), 0, -1):
        if now[number - 1] <= then[min(number, len(then)) - 1]:
            break
        since = number
    return since


def _biggest(changes: Counter, sign: int) -> dict | None:
    category = min(changes, key=lambda c: (-sign * changes[c], c), default=None)
    amount = sign * changes[category]
    return dict(category=category, amount=amount) if amount > 0 else None


def compare(found, spent: dict[tuple[str, str], int], before: tuple[date, date], ends: tuple[int, bool]) -> dict | None:
    """spent: by day and category, of both months. ends: the last day of the month that counts, and whether it still runs.
    While a month runs, only the same days of the month before are held against it."""
    start, end = before
    last, running = ends
    if not _kept_throughout(found, start):
        return None
    month, until = start.isoformat()[:7], last if running else end.day
    now, then = _adding_up(found.days, last), _adding_up(found.before, end.day)
    at_same_day = then[min(until, end.day) - 1]
    if not at_same_day:
        return None
    categories = Counter()
    for (day, category), paise in spent.items():
        if day.startswith(month) and _day(day) <= until:
            categories[category] += paise
    changes = Counter(found.categories)
    changes.subtract(categories)
    change = now[-1] - at_same_day
    rise, fall = _biggest(changes, 1), _biggest(changes, -1)
    # "Most of the difference" has to be true: at least half of it.
    main = rise if change > 0 else fall if change < 0 else None
    return dict(month=month, until=last if running else None, then=at_same_day, change=change,
                most=main["category"] if main and 2 * main["amount"] >= abs(change) else None,
                rise=rise, fall=fall, since=_ahead_since(now, then), now_days=now, then_days=then,
                categories=dict(categories))


def peak(days: dict[str, int], spent: dict[tuple[str, str], int]) -> dict | None:
    """The day with the most, and what most of it went on, if one thing did."""
    if not days:
        return None
    day = min(days, key=lambda d: (-days[d], d))
    mine = {category: paise for (when, category), paise in spent.items() if when == day}
    most = min(mine, key=lambda c: (-mine[c], c), default=None)
    tied = sum(paise == days[day] for paise in days.values()) > 1
    return None if tied else dict(date=day, amount=days[day],
                                   category=most if 2 * mine.get(most, 0) > days[day] else None)
