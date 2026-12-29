"""One view for the week, the habits page and the worked example."""
from dataclasses import dataclass
from datetime import date, timedelta
from fractions import Fraction
from math import ceil

from app.entries import Entry
from app.habit_charts import charts, path
from app.habit_nudges import opening
from app.habit_sums import analyse, estimates, groups, label, total
from app.habit_tries import may_ask, summary
from app.habit_text import cash, figure, headline
from app.i18n import strings
from app.pot_sums import Pot, first, progress
from app.wording import untagged


A_YEAR = 365  # more days sooner than this only says that the pace so far is next to nothing


def name_of(f, words):
    if f.kind == "day":
        return words["habits_weekdays"].split()[f.weekday-1]
    if f.kind == "small":
        return words["habits_small"]
    if f.kind == "well":
        return f.display or words["cat_"+f.key.split(":", 1)[1]]
    return label(f.rows)


def finding(f, words, pot, today):
    projection = path(pot, today, f.saves)
    name = untagged(name_of(f, words))
    evidence = f.evidence or f.rows
    count, amount = len(evidence), total(evidence)
    title = headline(f, name, count, words)
    day, other = f.usual or (0, 0)
    text = words["habits_" + ("third" if f.kind == "small" else f.kind)].format(
        fewer=figure(words, count//2), amount=cash(words, f.drop or f.saves))
    if not pot and f.saves:
        text += " " + words["habits_year"].format(year=cash(words, f.saves*12))
    return dict(yearly=f.saves*12/100, id=f.id, kind=f.kind, name=name, count=count, total=amount/100, saves=f.saves/100,
                weeks=[n/100 for n in f.weeks] if f.weeks else None, rising=f.rising, weekday=f.weekday,
                path_gain=projection and projection["gain"], usual=dict(day=day/100, other=other/100) if f.usual else None,
                title=title, text=text)


def goal(pot, today, freed, pots=()):
    if pot is None:
        return None
    beyond = None
    plan = progress(pot, today)
    percent = sooner = None
    if plan.rate:
        if pot.fixed:
            share = round(100*freed/(30*plan.rate)) if pot.due and pot.due > today else 0
            percent = share if 0 < share <= 100 else None
            if share > 100:
                # More than it needs: say so, and which goal the rest could go to.
                after = first([p for p in pots if p.id != pot.id])
                spare = int((freed - 30*plan.rate)//1000)*10
                beyond = dict(name=after.name, amount=spare) if after and spare else {}
        elif plan.ready:
            elapsed = (today-pot.started).days
            pace = Fraction(pot.saved, elapsed) if pot.due and elapsed and pot.saved else plan.rate
            sooner = ceil(pot.left / pace) - ceil(pot.left / (pace + Fraction(freed, 30)))
            sooner = sooner if sooner <= A_YEAR else None
    return dict(id=pot.id, name=pot.name, fixed=pot.fixed, percent=percent, sooner=sooner, beyond=beyond)


def so_far(entries, today, words):
    """What was bought again and again, told as a plain sum until there is enough for a finding."""
    again = [rows for rows in groups([e for e in entries if 0 <= (today-e.day).days < 28]).values() if len(rows) > 1]
    if not again:
        return None
    rows = max(again, key=lambda rows: (total(rows), len(rows)))
    return words["habits_cost"].format(name=untagged(label(rows)), count=figure(words, len(rows)), total=cash(words, total(rows)))


def days_detail(entries, today):
    """What each of the last 28 days came to, with its three largest purchases, for the calendar."""
    found = []
    for age in range(27, -1, -1):
        day = today-timedelta(age)
        rows = sorted((e for e in entries if e.day == day), key=lambda e: (-e.amount_paise, e.id))
        found.append(dict(date=str(day), total=total(rows)/100, top=[dict(item=e.item, amount=e.amount_paise/100) for e in rows[:3]]))
    return found


def page(entries, pots, today, language, tries=(), prefs=None):
    count, missing, found = analyse(entries, today)
    words = strings(language)
    estimates(found)
    freed = sum(f.saves for f in found)
    pot = first(pots)
    status = summary(tries, entries, today, words, pot, prefs)
    attempt = status["try"]
    kept = attempt and attempt["state"] == "kept" and attempt["saved"] and not attempt["put"]
    ask = not pot and bool(kept or pots or freed)
    ask = ask and may_ask(prefs, today, attempt["id"] if kept else 0)
    spent = total(e for e in entries if 0 <= (today-e.day).days < 28)
    emergency = ((spent+99999)//100000)*1000 if spent and not pot else None
    nudge = opening(prefs, entries, today, words, pot, attempt, missing is None)
    return {"ready": missing is None, "missing": missing, "expenses": count, "could_free": freed//100,
            "ask_goal": ask, "emergency": emergency, "goal": goal(pot, today, freed, pots), "findings": [finding(f, words, pot, today) for f in found],
            "so_far": so_far(entries, today, words) if missing else None,
            "days_detail": days_detail(entries, today),
            **charts(entries, today, found, pot), **status, "nudge": nudge, "nudges": prefs["enabled"] if prefs else True}


@dataclass(frozen=True)
class Book:
    entries: list
    pot: Pot
    today: date
    claims: list  # insights prepared for it, which are checked like any that a model gives


def example_book(language):
    today = date(2026, 12, 26)
    trip, milk, coffee, swiggy, uber, vegetables = strings(language)["habits_sample"].split("/")
    pot = Pot(1, trip, "trip", 5000000, date(2027, 3, 31), None, today-timedelta(60),
              1, 1, 1850000, 0, today-timedelta(60), True)
    rows = []

    def add(age, item, price, category):
        rows.append(Entry(len(rows)+1, 1, item, price, category, today-timedelta(age), False, 1))

    for i in range(28):
        add(i, milk, 3400, "milk_dairy")
        if i % 4 == 1:
            add(i, coffee, 6500, "chai_snacks")
        if i % 7 == 0:
            add(i, vegetables, 17500, "vegetables_fruit")
    for start, prices in enumerate(((210, 210), (300, 310), (260, 260, 260), (320, 330, 330))):
        for i, price in enumerate(prices):
            add((3-start)*7+i*2, swiggy, price*100, "eating_out")
    for i, snack in enumerate(strings(language)["habits_snacks"].split("/")):
        for offset in (1, 3, 5):
            add(i*7+offset, snack, 6000, "chai_snacks")
    for age in (0, 7, 14, 28, 35, 42, 49):
        add(age, uber, 16000 if age < 28 else 24000, "local_travel")
    metro, netflix, hotstar = strings(language)["insight_sample"].split("/")
    for age in (3, 10, 17):
        add(age, metro, 4000, "local_travel")
    add(18, netflix, 64900, "entertainment")
    add(12, hotstar, 29900, "entertainment")

    def claim(kind, one, less, fewer):
        shown = [e for e in rows if e.item in (one, less) and (today-e.day).days < 28]
        skip = next(e.id for e in shown if e.item == less)
        return dict(kind=kind, ids=[e.id for e in shown], skip=skip, fewer=fewer, when=None)

    claims = [claim("together", uber, swiggy, 3), claim("overlap", netflix, hotstar, 1), claim("instead", metro, uber, 1)]
    return Book(rows, pot, today, claims)


def example(language):
    book = example_book(language)
    return {**page(book.entries, [book.pot], book.today, language), "example": True}
