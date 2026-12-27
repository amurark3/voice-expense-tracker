"""Only whole paise cross the money boundary. A missing month is not a zero."""
from collections import defaultdict
from datetime import date, timedelta

from app.money_cards import cards

SHOWN = 6  # months beside each other
_TOTALS = """
SELECT CAST(day AS TEXT),category,CAST(SUM(amount_paise) AS BIGINT) FROM entries
 WHERE list_id=? AND day BETWEEN ? AND ? GROUP BY day,category
UNION ALL SELECT CAST(day AS TEXT),NULL,CAST(SUM(amount_paise) AS BIGINT) FROM income
 WHERE list_id=? AND day BETWEEN ? AND ? GROUP BY day
"""


def _number(month: str) -> int:
    return int(month[:4]) * 12 + int(month[5:7]) - 1


def _month(number: int) -> str:
    return f"{number // 12:04}-{number % 12 + 1:02}"


def window(first: date, today: date) -> tuple[date, date]:
    """The six months up to this one, or the six before those, and so on, until the open one is among them.
    The same six stay while someone steps through them."""
    now, opened = (_number(day.isoformat()) for day in (today, first))
    last = now - (now - opened) // SHOWN * SHOWN
    start = date.fromisoformat(_month(max(last - SHOWN + 1, 12)) + "-01")
    if last == now:
        return start, today
    return start, date.fromisoformat(_month(last + 1) + "-01") - timedelta(1)


def _rows(db, owner, start, end):
    days = (owner, start.isoformat(), end.isoformat())
    return [tuple(row) for row in db.execute(_TOTALS, (*days, *days)).fetchall()]


def _sums(rows):
    groups = defaultdict(lambda: dict(spent=0, income=0))
    for day, category, amount in rows:
        groups[day[:7]]["income" if category is None else "spent"] += amount
    return groups


def _months(groups, start, end, oldest):
    """Every month from the first that has something, oldest first. One in between without anything is there, but empty."""
    if not oldest:
        return []
    numbers = range(max(_number(start.isoformat()), _number(oldest.isoformat())), _number(end.isoformat()) + 1)
    return [dict(month=_month(n), **groups.get(_month(n), dict(spent=0, income=0))) for n in numbers]


def report(store, owner, days, span, today, earliest):
    """days: of the open month. span: what the sums are read for, its own month and the one before included.
    Returns the first day there is anything, the money of the page, and what was spent by day and category."""
    first, last = days
    with store._db() as db:
        rows = _rows(db, owner, *span)
        start = db.execute("SELECT CAST(MIN(day) AS TEXT) FROM income WHERE list_id=?", (owner,)).fetchone()[0]
        receipts = db.execute("SELECT item,day,kind,amount_paise AS amount FROM income WHERE list_id=?"
                              " AND day BETWEEN ? AND ? ORDER BY day DESC,id DESC LIMIT 500",
                              (owner, first.isoformat(), last.isoformat())).fetchall()
        accounts = cards(db, owner, today)
    oldest = min(filter(None, (earliest, start and date.fromisoformat(start))), default=None)
    groups = _sums(rows)
    mine = groups.get(first.isoformat()[:7])
    money = dict(customs=store.customs(owner), months=_months(groups, *window(first, today), oldest),
                 report=dict(mine, stayed=mine["income"] - mine["spent"]) if mine and mine["income"] else None,
                 receipts=list(map(dict, receipts)), cards=list(accounts.values()))
    return oldest, money, {(day, category): amount for day, category, amount in rows if category is not None}


def for_question(db, owner, first, today):
    """The money of one month, also when it only has income. full: it has something in its first days and in every part."""
    from app.period import month_end
    rows = _rows(db, owner, first, min(today, month_end(first)))
    if not rows:
        return None
    days = {int(day[-2:]) for day, _, _ in rows}
    [group] = _sums(rows).values()
    return dict(group, stayed=group["income"] - group["spent"],
                full=min(days) <= 3 and {min(3, (day - 1) // 7) for day in days} == {0, 1, 2, 3})


def this_month(store, owner, today):
    """What came in, was spent and stayed so far, in paise. None for a month without anything."""
    with store._db() as db:
        return for_question(db, owner, today.replace(day=1), today)
