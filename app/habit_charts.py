"""The figures behind the charts. Divide by 100 only after allocating whole paise."""
from collections import Counter
from datetime import timedelta
from fractions import Fraction

from app.habit_sums import group, total


def path(pot, today, extra):
    if not pot or not pot.due or pot.due <= today:
        return None
    age = (today-pot.since).days if pot.since else 0
    if age < 14 and not pot.monthly:
        return None
    pace = Fraction(pot.saved, age) if age >= 14 else Fraction(pot.monthly, 30)
    days = (pot.due-today).days
    now = min(pot.target, pot.saved+int(days*pace))
    improved = min(pot.target, pot.saved+int(days*(pace+Fraction(extra, 30))))
    return {"from": str(today), "to": str(pot.due), "target": pot.target/100,
            "now": [pot.saved/100, now/100], "with": [pot.saved/100, improved/100], "gain": (improved-now)/100}


def _allocate(found, start):
    keep = Counter()
    for f in found:
        rows = [e for e in f.rows if e.day >= start]
        if not rows or not f.saves:
            continue
        # Cumulative division gives the last category any remaining paisa.
        cost, running, assigned = total(rows), 0, 0
        for e in sorted(rows, key=lambda e: e.category):
            running += e.amount_paise
            share = min(cost, f.saves)*running//cost
            keep[e.category] += share-assigned
            assigned = share
    return keep


def charts(entries, today, found, pot):
    start = today-timedelta(27)
    grid, categories, weekdays = [0]*28, Counter(), Counter()
    for e in entries:
        if start <= e.day <= today:
            categories[e.category] += e.amount_paise
            if group(e):
                grid[(e.day-start).days] += e.amount_paise
                weekdays[e.day.isoweekday()] += e.amount_paise
    peak = max(weekdays.values(), default=0)
    best = [d for d in weekdays if weekdays[d] == peak]
    keep = _allocate(found, start)
    where = [dict(category=k, amount=categories[k]/100, keep=keep[k]/100)
             for k in sorted(categories, key=lambda k: (-categories[k], k))[:5]]
    return dict(where=where, grid_from=str(start), grid=[p/100 for p in grid],
                weekday=best[0] if len(best) == 1 else None, path=path(pot, today, found[0].saves if found else 0))
