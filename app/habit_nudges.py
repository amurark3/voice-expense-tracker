"""One daily in-app reminder. The page acknowledges open-time reminders when displayed."""
from dataclasses import replace
from datetime import timedelta
from hashlib import sha256

from app.database import Gone
from app.entries import Entry
from app.habit_sums import analyse, group, groups, median, subscription, total
from app.habit_tries import by_date, evaluate, heading, matches, title
from app.i18n import strings
from app.pot_sums import first
from app.rules import week_start, paise_of
from app.story import was_hard
from app.summary import EVERYDAY, week_facts
from app.wording import untagged
from app.habit_text import cash, figure, sentences


def _id(owner, today, kind):
    return sha256(f"{owner}/{today}/{kind}".encode()).hexdigest()[:24]


def _allowed(prefs, entries, today):
    if not prefs["enabled"] or prefs["last"] == str(today):
        return False
    facts = week_facts(entries, today)
    if facts:
        return not was_hard(facts)
    # Before the first purchase of a new week, last week still matters.
    return all(e.category in EVERYDAY for e in entries if e.day >= week_start(today)-timedelta(7))


def _nudge(owner, today, kind, text, attempt, pot, words, skip=True):
    if pot:
        text += " " + words["habits_goal_reason" if kind in ("day", "end") or not skip else "habits_for"].format(goal=untagged(pot.name))
    return {"id": _id(owner, today, kind), "kind": kind, "text": text, "try": bool(attempt)}


def opening(prefs, entries, today, words, pot, attempt, ready):
    if not prefs or not _allowed(prefs, entries, today):
        return None
    if attempt and attempt["state"] in ("kept", "missed", "unsure"):
        if attempt["to"] == str(today-timedelta(1)):
            text = words["habits_end"].format(name=attempt["name"]) + " " + words["habits_"+attempt["state"]]
            return _nudge(prefs["owner"], today, "end", text, True, pot, words)
    if not ready or any(e.day == today for e in entries):
        return None
    items = groups([e for e in entries if (today-e.day).days < 28])
    days = groups([e for rows in items.values() if len(rows) > 1 for e in rows], lambda e: e.day.isoweekday())
    day = today.isoweekday()
    if len({e.day for e in days[day]}) < 3 or any(total(v) >= total(days[day]) for k, v in days.items() if k != day):
        return None
    text = words["habits_today"].format(day=words["habits_weekdays"].split()[day-1])
    return _nudge(prefs["owner"], today, "day", text, False, pot, words)


def _match(e, entries, tries, found, today, before):
    key = group(e) or (subscription(e) if before else None)
    if not key:
        return None
    if tries and not tries[0]["answer"] and 0 <= (today-tries[0]["start"]).days < 7 and matches(tries[0], e):
        return tries[0]["price"], True
    for f in (found if before else found[:1]):
        if f.kind == "well" or not any(group(r, True) == key for r in f.rows):
            continue
        if f.kind == "small" and (e.amount_paise > 10000 or today.isoweekday() in f.excluded_days):
            continue
        if f.weekday and f.weekday != today.isoweekday():
            continue
        if before or sum(r.day >= week_start(today) and group(r) == key for r in entries) >= 3:
            return median([r for r in f.rows if group(r, True) == key]), False
    return None


def _purchase(order, entries, today):
    if not order.get("thing"):
        return []
    name = order["thing"]
    category = order.get("category")
    e = Entry(0, 0, name, paise_of(order["amount"]), category or "eating_out", today, False, 1)
    if category:
        return [e]
    # The known purchase supplies the category. Avoid inferring a ride from an unrelated description.
    key = group(e)
    known = next((r for r in entries if key and (group(r) or subscription(r)) == key), None)
    return [replace(e, category=known.category)] if known else []


def _progress(t, entries, today, words):
    """(name, count, what to say while another one is still within the plan), counted as on the page of the try."""
    state, count, _, _ = evaluate(t, by_date(entries), today)
    room = count < t["limit"]
    name, times = (None, None) if t["weekday"] else (title(t, words), count)
    return name, times, room and heading(t, words, state, count)


def _offer(caller, entries, tries, found, view, order):
    today = caller.today
    if order:
        bought = _purchase(order, entries, today)
    else:
        ids = {c["after"]["id"] for c in view["changes"] if not c["before"] and c["after"]}
        bought = [e for e in entries if e.id in ids and e.day == today]
    for e in bought:
        match = _match(e, entries, tries, found, today, order is not None)
        if match:
            price, active = match
            words = strings(caller.language)
            name, count, within = _progress(tries[0], entries, today, words) if active and not order else (None, None, None)
            if within:
                return sentences(caller.language, within, "").strip(), active, False
            count = count or sum(r.day >= week_start(today) and group(r) == group(e) for r in entries)
            estimate = ((paise_of(order["amount"]) if order else price)+500)//1000*1000
            if not estimate:
                continue
            text = words["habits_before" if order else "habits_after"].format(
                name=name or untagged(e.item), count=figure(words, count), amount=cash(words, estimate))
            return text, active, True


def with_nudge(caller, view, order=None):
    today, owner = caller.today, caller.list_id
    if order is None and not any(not c["before"] and c["after"] and c["after"]["date"] == str(today)
                                 for c in view.get("changes", [])):
        return view
    pots, entries, tries, prefs = caller.store.week_data(owner, today-timedelta(99), today)
    if not _allowed(prefs, entries, today):
        return view
    offer = _offer(caller, entries, tries, analyse(entries, today)[2], view, order)
    if not offer:
        return view
    kind = "before" if order else "after"
    text, active, skip = offer
    nudge = _nudge(owner, today, kind, text, active, first(pots), strings(caller.language), skip)
    if _claim(caller, nudge["id"]):
        return {**view, "nudge": nudge}
    return view


def _claim(caller, number):
    """One writer wins even when two copies have read the same book."""
    with caller.store._db(write=True) as db:
        return db.execute("INSERT INTO habit_nudges(list_id,last_day,last_id) VALUES(?,?,?)"
                          " ON CONFLICT(list_id) DO UPDATE SET last_day=excluded.last_day,last_id=excluded.last_id"
                          " WHERE habit_nudges.enabled=1 AND (habit_nudges.last_day IS NULL OR"
                          " habit_nudges.last_day<excluded.last_day) RETURNING list_id",
                          (caller.list_id, str(caller.today), number)).fetchone() is not None


def seen(caller, number):
    if number not in {_id(caller.list_id, caller.today, k) for k in ("before", "after", "day", "end")}:
        raise Gone(number)
    _claim(caller, number)
