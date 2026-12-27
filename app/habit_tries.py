"""Freeze the starting comparison, never the week's expenses. Writes hold the book lock."""
import json
from collections import defaultdict
from datetime import timedelta

from app.database import Gone
from app.entries import week_data
from app.habit_sums import analyse, group, label, median, total
from app.limits import count_with
from app.pot_sums import first
from app.pots import PotChange, checked
from app.rules import InvalidAction, paise_of
from app.wording import untagged
from app.habit_text import cash, figure


def plan_for(f, limit=None):
    if f.kind not in ("often", "small", "day"):
        raise InvalidAction("finding")
    usual = (len(f.rows)+3)//4
    if limit is not None and (f.kind != "often" or not 0 <= limit < usual):
        raise InvalidAction("limit")
    if f.kind == "day":
        usual, limit = f.usual
    elif f.kind == "small":
        limit = usual*2//3
    elif limit is None:
        limit = usual-1
    rows = f.evidence or f.rows
    return dict(purchases=len(rows), members=sorted({group(e) for e in rows}), excluded=list(f.excluded_days),
                finding=f.id, kind=f.kind, key=f.key, name=label(f.rows) if f.kind == "often" else "",
                weekday=f.weekday, usual=usual, limit=limit, price=median(rows),
                cost=total(rows)//4)


def matches(t, e):
    key = group(e)
    if not key:
        return False
    if t["kind"] == "often":
        return key == t["key"]
    if "members" in t and key not in t["members"]:
        return False
    if t["kind"] == "small":
        return e.amount_paise <= 10000 and e.day.isoweekday() not in t.get("excluded", [])
    return e.day.isoweekday() == t["weekday"]


def counts(t, e):
    """What they had already bought when they began is not held against them."""
    return matches(t, e) and not (e.day == t["start"] and e.id in t.get("before", ()))


def by_date(entries):
    days = defaultdict(list)
    for e in entries:
        days[e.day].append(e)
    return days


def evaluate(t, days, today):
    calendar, purchases = [], []
    for i in range(7):
        day = t["start"]+timedelta(i)
        rows = days.get(day, [])
        bought = [e for e in rows if counts(t, e)]
        purchases.extend(bought)
        state = "ahead" if day > today else "bought" if bought else "clear" if rows else "empty"
        calendar.append(dict(date=str(day), state=state))
    count = total(purchases) if t["weekday"] else len(purchases)
    state = t["answer"]
    if not state:
        if today <= day:
            state = "running"
        elif sum(d["state"] != "empty" for d in calendar) < 4:
            state = "unsure"
        else:
            state = "kept" if count <= t["limit"] else "missed"
    # Older plans stored only the ceiling. Use its lower bound, never over-credit.
    purchases = t.get("purchases", max(4, 4*t["usual"]-3))
    # Believed without entries, they may still have bought up to the limit.
    spent = max(count, t["limit"]) if t["answer"] == "kept" else count
    difference = t["usual"]-spent if t["weekday"] else (purchases-4*spent)*t["price"]//4
    saved = min(t["cost"], max(0, difference))
    return state, count, saved, calendar


def title(t, words):
    if t["weekday"]:
        return words["habits_weekdays"].split()[t["weekday"]-1]
    return untagged(t["name"]) or words["habits_small"]


def heading(t, words, state, count):
    """A week nobody wrote down has no count to tell. Neither has one we took their word for."""
    name = title(t, words)
    if t["answer"] or state == "unsure":
        return name
    money = t["weekday"]
    count, limit = (cash(words, n) if money else figure(words, n) for n in (count, t["limit"]))
    key = "habits_spent" if money else "habits_count" if state == "running" else "habits_ended"
    return words[key].format(name=name, count=count, limit=limit)


def may_ask(prefs, today, kept_id):
    return (not prefs or not prefs["dismissed"] or
            (kept_id > prefs["kept_id"] and prefs["dismissed"] <= str(today-timedelta(7))))


def show(t, days, today, words, pot, prefs=None):
    state, count, saved, calendar = evaluate(t, days, today)
    divisor = 100 if t["weekday"] else 1
    text = words["habits_"+state]
    if state == "kept" and saved and not t["batch"] and (pot or may_ask(prefs, today, t["id"])):
        text = words["habits_put" if pot else "habits_towards"].format(
            amount=cash(words, saved), goal=untagged(pot.name) if pot else "")
    return {"id": t["id"], "finding": t["finding"], "from": str(t["start"]), "to": calendar[-1]["date"],
            "name": title(t, words), "usual": t["usual"]/divisor, "limit": t["limit"]/divisor, "count": count/divisor,
            "days": calendar, "state": state, "saved": saved/100 if state in ("kept", "missed") else 0,
            "title": heading(t, words, state, count), "text": text, "put": bool(t["batch"])}


def summary(tries, entries, today, words, pot, prefs=None):
    days = by_date(entries)
    outcomes = [evaluate(t, days, today)[:3] for t in tries]
    states = [s for s, _, _ in outcomes]
    kept = sum(saved for state, _, saved in outcomes if state == "kept")
    done = dict(kept_amount=kept/100, kept=states.count("kept"), ended=sum(s in ("kept", "missed", "unsure") for s in states),
                put=sum(t["moved"] or 0 for t in tries)/100)
    return {"try": show(tries[0], days, today, words, pot, prefs) if tries else None, "done": done}


def start(db, owner, today, entries, tries, finding, request, limit=None):
    if prior := next((t for t in tries if t["request"] == request), None):
        return prior
    if tries and not tries[0]["answer"] and (today-tries[0]["start"]).days < 7:
        raise InvalidAction("running")
    chosen = next((f for f in analyse(entries, today)[2] if f.id == finding), None)
    if not chosen:
        raise Gone(finding)
    plan = plan_for(chosen, limit)
    plan["before"] = [e.id for e in entries if e.day == today and matches(plan, e)]
    number = db.execute("INSERT INTO habit_tries(list_id,request_id,started,finished,plan)"
                        " VALUES(?,?,?,?,?) RETURNING id",
                        (owner, request, str(today), str(today+timedelta(6)), json.dumps(plan))).fetchone()[0]
    return dict(plan, id=number, start=today, answer=None, batch=None)


def current(tries, number):
    if not tries or tries[0]["id"] != number:
        raise Gone(number)
    return tries[0]


def update(db, owner, today, t, days, *, limit=None, answer=None):
    state = evaluate(t, days, today)[0]
    if limit is not None:
        if state != "running" or t["kind"] != "often" or not 0 <= limit < t["usual"]:
            raise InvalidAction("limit")
        t["limit"] = limit
        plan = {k: t[k] for k in ("finding", "kind", "key", "name", "weekday", "usual", "limit", "price", "cost",
                                     "purchases", "members", "excluded", "before") if k in t}
        db.execute("UPDATE habit_tries SET plan=? WHERE list_id=? AND id=?", (json.dumps(plan), owner, t["id"]))
    else:
        if state != ("running" if answer == "stopped" else "unsure"):
            raise InvalidAction("answer")
        t["answer"] = answer
        db.execute("UPDATE habit_tries SET answer=? WHERE list_id=? AND id=?", (answer, owner, t["id"]))
    return t


def put(caller, number, request, fields, expected_goal=None, expected_saved=None):
    store, owner, today = caller.store, caller.list_id, caller.today
    with store._change(owner) as db:
        pots, entries, tries, _ = week_data(db, owner, today-timedelta(99), today)
        t = next((t for t in tries if t["id"] == number), None)
        if not t:
            raise Gone(number)
        prior = store._batch(db, owner, request)
        if t["put_request"] == request:
            if prior and prior[0] == t["batch"]:
                return prior
            raise Gone(request)
        pot = first(pots)
        state, _, saved, _ = evaluate(current(tries, number), by_date(entries), today)
        if expected_goal is not None and (not pot or pot.id != expected_goal):
            raise InvalidAction("goal")
        if expected_saved is not None and saved != paise_of(expected_saved):
            raise InvalidAction("saved")
        if prior or t["batch"] or state != "kept" or not saved or bool(pot) == bool(fields):
            raise InvalidAction("put")
        if any(other["put_request"] == request for other in tries):
            raise Gone(request)
        if pot:
            change = PotChange(today, "put", pot.id, {"amount": saved})
        else:
            change = PotChange(today, "create", None, dict(checked(fields, today), saved=saved))
        count_with(db, caller, "edit", caller.settings.edits_per_day)
        done = store._apply(db, owner, [], request, change)
        db.execute("UPDATE habit_tries SET put_batch=?, put_request=? WHERE list_id=? AND id=?",
                   (done[0], request, owner, number))
        return done
