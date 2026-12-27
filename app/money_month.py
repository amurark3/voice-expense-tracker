"""Only whole paise cross the money boundary. A missing month is not a zero."""
from collections import Counter, defaultdict
from datetime import date, timedelta

from app.money_cards import cards

# Choose twelve non-empty months through the selected one, including income-only months.
_TOTALS = """
WITH daily AS (
 SELECT day,category,amount_paise AS amount FROM entries WHERE list_id=? AND day<=?
 UNION ALL SELECT day,NULL,amount_paise FROM income WHERE list_id=? AND day<=?
), dated AS (SELECT SUBSTR(CAST(day AS TEXT),1,7) AS m,day,category,amount FROM daily)
SELECT m,CAST(day AS TEXT),category,CAST(SUM(amount) AS BIGINT)
 FROM dated WHERE m IN (SELECT DISTINCT m FROM dated ORDER BY m DESC LIMIT 12)
 GROUP BY m,day,category ORDER BY m DESC
"""


def _compare(months, first, today):
    key = first.isoformat()[:7]
    previous = (first - timedelta(days=1)).isoformat()[:7] if first > date.min else None
    if key not in months or not months[key]["income"]:
        return dict(reason="no_income")
    if not previous or previous not in months or first == today.replace(day=1):
        return dict(reason="partial")
    now, then = months[key], months[previous]
    if not then["income"]:
        return dict(reason="missing_before")
    if not now["full"] or not then["full"]:
        return dict(reason="partial")
    changes = now["categories"].copy()
    changes.subtract(then["categories"])
    most = min(changes, key=lambda c: (-abs(changes[c]), c), default=None)
    return dict(change=now["stayed"] - then["stayed"], category=most if changes[most] else None, delta=changes[most])


def _months(rows):
    groups = defaultdict(lambda: dict(days=set(), categories=Counter(), income=0))
    for month, day, category, amount in rows:
        group = groups[month]
        group["days"].add(int(day[-2:]))
        if category is None:
            group["income"] += amount
        else:
            group["categories"][category] += amount
    for month, group in groups.items():
        days = group.pop("days")
        spent = sum(group["categories"].values())
        full = min(days) <= 3 and {min(3, (day-1)//7) for day in days} == {0, 1, 2, 3}
        group.update(month=month, spent=spent, stayed=group["income"]-spent, full=full)
    return groups


def report(store, owner, first, end, today, earliest):
    last = end.isoformat()
    with store._db() as db:
        rows = db.execute(_TOTALS, (owner, last, owner, last)).fetchall()
        start = db.execute("SELECT MIN(day) FROM income WHERE list_id=?", (owner,)).fetchone()[0]
        receipts = db.execute("SELECT item,day,kind,amount_paise AS amount FROM income WHERE list_id=?"
                              " AND day BETWEEN ? AND ? ORDER BY day DESC,id DESC LIMIT 500",
                              (owner, first.isoformat(), last)).fetchall()
        accounts = cards(db, owner, today)
    months = _months(rows)
    comparison = _compare(months, first, today)
    for group in months.values():
        del group["categories"]
        del group["full"]
    return dict(first=min(earliest, start[:7]) if start else earliest,
                money=dict(customs=store.customs(owner), months=list(months.values()), comparison=comparison,
                           receipts=list(map(dict, receipts)), cards=list(accounts.values())))


def for_question(db, owner, first, today):
    """Use the ledger's daily sums and coverage rule, including for an income-only month."""
    from app.period import month_end
    end = min(today, month_end(first)).isoformat()
    rows = db.execute(_TOTALS, (owner, end, owner, end)).fetchall()
    return _months(rows).get(first.isoformat()[:7])


def this_month(store, owner, today):
    """What came in, was spent and stayed so far, in paise. None for a month without anything."""
    with store._db() as db:
        return for_question(db, owner, today.replace(day=1), today)
