"""One view for the week, the habits page and the worked example."""
from datetime import date, timedelta
from fractions import Fraction
from math import ceil

from app.entries import Entry
from app.habit_charts import charts, path
from app.habit_nudges import opening
from app.habit_sums import analyse, label, total
from app.habit_tries import summary
from app.i18n import strings
from app.pot_sums import Pot, first, progress
from app.wording import grouped_money as money, untagged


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
    title = words["habits_cost"].format(name=name, count=count, total=money(amount)) if count >= 2 else name
    day, other = f.usual or (0, 0)
    text = words["habits_" + ("third" if f.kind == "small" else f.kind)].format(
        fewer=count//2, amount=money(f.drop or f.saves), day=money(day), other=money(other))
    if not pot and f.saves:
        text += " " + words["habits_year"].format(year=money(f.saves*12))
    return dict(yearly=f.saves*12/100, id=f.id, kind=f.kind, name=name, count=count, total=amount/100, saves=f.saves/100,
                weeks=[n/100 for n in f.weeks] if f.weeks else None, rising=f.rising, weekday=f.weekday,
                path_gain=projection and projection["gain"], usual=dict(day=day/100, other=other/100) if f.usual else None,
                title=title, text=text)


def goal(pot, today, freed):
    if pot is None:
        return None
    plan = progress(pot, today)
    percent = sooner = None
    if plan.rate:
        if pot.fixed:
            percent = round(100*freed/(30*plan.rate))
        elif plan.ready:
            elapsed = (today-pot.started).days
            pace = Fraction(pot.saved, elapsed) if pot.due and elapsed and pot.saved else plan.rate
            sooner = ceil(pot.left / pace) - ceil(pot.left / (pace + Fraction(freed, 30)))
    return dict(id=pot.id, name=pot.name, fixed=pot.fixed, percent=percent, sooner=sooner)


def page(entries, pots, today, language, tries=(), prefs=None):
    count, missing, found = analyse(entries, today)
    words = strings(language)
    freed = sum(f.saves for f in found)//1000*1000
    pot = first(pots)
    status = summary(tries, entries, today, words, pot)
    attempt = status["try"]
    kept = attempt and attempt["state"] == "kept"
    ask = not pot and bool(kept or pots or freed)
    if prefs and prefs["dismissed"]:
        ask = bool(ask and kept and attempt["id"] > prefs["kept_id"]
                   and prefs["dismissed"] <= str(today-timedelta(7)))
    spent = total(e for e in entries if 0 <= (today-e.day).days < 28)
    emergency = ((spent+99999)//100000)*1000 if spent and not pot else None
    nudge = opening(prefs, entries, today, words, pot, attempt, missing is None)
    return {"ready": missing is None, "missing": missing, "expenses": count, "could_free": freed//100,
            "ask_goal": ask, "emergency": emergency, "goal": goal(pot, today, freed), "findings": [finding(f, words, pot, today) for f in found],
            **charts(entries, today, found, pot), **status, "nudge": nudge, "nudges": prefs["enabled"] if prefs else True}


def example(language):
    today = date(2026, 12, 26)
    trip, milk, coffee, swiggy, uber, vegetables = strings(language)["habits_sample"].split("/")
    pot = Pot(1, trip, "trip", 5000000, date(2027, 3, 31), None, today-timedelta(60),
              1, 1, 1850000, 0, today-timedelta(60), True)
    rows = []

    def add(age, item, price, category):
        rows.append(Entry(len(rows)+1, 1, item, price, category, today-timedelta(age), False, 1))

    for i in range(28):
        add(i, milk, 3400, "milk_dairy")
        if i % 2 == 0:
            add(i, coffee, 6500, "chai_snacks")
        if i % 3 == 0:
            add(i, swiggy, 31000, "eating_out")
        if i % 4 == 1:
            add(i, uber, 18500, "local_travel")
        if i % 7 == 0:
            add(i, vegetables, 17500, "vegetables_fruit")
    return {**page(rows, [pot], today, language), "example": True}
