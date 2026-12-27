"""Short references with a narrow, whole-utterance grammar for changes."""
import re
from datetime import date, timedelta
from math import ceil

from app.answers import _asked_about, _by_item
from app.chat_memory import latest, subject
from app.chat_phrases import (ALTERNATIVE, BESIDE, BY, EDIT, EDIT_IT, HOW_LONG, IT, LAST, LIMITS, MONEY, MONTHLY,
                              MORE, PUT, REMOVE, SKIP, STATUS, TEA, WHY)
from app.goal_request import GoalRequest
from app.period import month_end
from app.i18n import strings
from app.income_talk import _named_months
from app.names import find_name
from app.plain_words import only_points
from app.pot_talk import PotStep, _finish, agreed
from app.reply import Lookup, Understood
from app.rules import Action, InvalidAction, paise_of
from app.speech import YESTERDAY_WORDS, exact, spoken_numbers, tokens
from app.wording import fit, grouped_money as money, has_words, plain, untagged

A_COUNT = 10_00  # paise. "Make it 2" after a tea for 40 may as well mean two teas


def _amount(pattern, said):
    m = re.fullmatch(pattern.replace("#", MONEY), said)
    if m:
        try:
            return paise_of(next(g for g in m.groups() if g).replace(",", ""))
        except InvalidAction:
            return 0


def _step(step):
    return Understood([], step.question, None, pot=step)


def ask(words, key="convo_clarify"):
    return _step(PotStep(question=words[key]))


def _doubtful(entry, amount):
    return amount <= A_COUNT and amount * 4 <= entry.amount_paise


def _entry(words, rows, amount, remove=False, goal=None):
    """goal: one that may be meant as well."""
    if not rows or not (amount or remove):
        return ask(words)
    first = rows[0]
    if len(rows) > 1 or goal or not remove and _doubtful(first, amount):
        labels = [f"{untagged(e.item)} ₹{money(e.amount_paise)}" for e in rows[:3]]
        if remove or labels.count(labels[0]) > 1:
            return _step(PotStep(words["convo_clarify"] + " " + ", ".join(labels)))
        names = ", ".join([*([untagged(goal.name)] if goal else []), *labels])
        q = words["convo_choice"].format(names=names, first=labels[0] + " → ₹" + money(amount))
        choices = [[e.id, e.version, e.item, e.amount_paise] for e in rows[:3]]
        return _step(PotStep(q, waiting=dict(ask="entry", choices=choices, amount=amount)))
    action = Action("delete" if remove else "change", first.id, None, amount, None, None)
    return Understood([action], None, None)


def _current(store, owner, today, refs):
    """The entries in focus, or nothing when one of them was changed or removed since."""
    rows = {e.id: e for e in store.entries_between(owner, today-timedelta(14), today)} if refs else {}
    if any(i not in rows or rows[i].version != v for i, v in refs or ()):
        return []
    return [rows[i] for i, _ in refs or ()]


def _entries(store, owner, today, words, refs, amount, remove=False):
    return _entry(words, _current(store, owner, today, refs), amount, remove)


def _says_name(store, owner, action, text, today, language):
    names = [e.item for e in store.entries_between(owner, today-timedelta(14), today) if e.id == action.entry_id]
    shown = store.vocabulary(owner, language, today-timedelta(14))[1] if language else {}
    return any(find_name(name, text) for item in names for name in (item, shown.get(item, item)))


def pointed(store, owner, text, today, words, understood, turns, language=None):
    """The model found a change without telling the name. The name may be there all the same, or "the last one", which
    says which without any memory. Anything else can only mean the one entry in focus."""
    if all(_says_name(store, owner, a, text, today, language) for a in understood.actions if a.type != "add"):
        return understood
    action, *more = understood.actions
    if more or action.type == "add" or action.amount_paise and action.amount_paise not in exact(spoken_numbers([text])):
        return ask(words)
    focus = subject(turns).get("entries")
    rows = _current(store, owner, today, focus)
    if only_points(text) and LAST.search(plain(text)) and (not focus or rows and rows[0].id == action.entry_id):
        return understood
    if action.type != "change":
        return ask(words)
    if len(rows) > 1 and action.amount_paise and not (action.item or action.category or action.day):
        return _entry(words, rows, action.amount_paise)
    return understood if [e.id for e in rows] == [action.entry_id] else ask(words)


def _in_focus(turns, pots):
    """The goals talked about that are still there, the newest first."""
    ids = list(dict.fromkeys(t["pot"][0] for t in reversed(turns) if t.get("pot")))
    return [p for i in ids for p in pots if p.id == i]


def deposit(store, owner, today, lang, step, turns):
    """The model understood a deposit without a name. The one goal in focus is meant."""
    waiting = step.waiting or {}
    if waiting.get("ask") != "which" or waiting["kind"] != "put":
        return step
    pots = store.pots(owner, today)
    p, *others = _in_focus(turns, pots) or [None]
    if others or not p or [p.id, p.batch] != latest(turns, "pot") or len(waiting["choices"]) != len(pots):
        return step
    return _finish(dict(kind="put", id=p.id, batch=p.batch, fields=waiting["fields"]), pots, today, lang)


def _plan(p, month, today, words):
    due = month_end(date(today.year + (month < today.month), month, 1))
    days = (due-today).days
    if days <= 0 or p.left <= 0:
        return ask(words)
    # Round numbers, as on the page of the goal: up, so that they are never too little.
    monthly = ceil(p.left*30/days/100)
    monthly = monthly if monthly < 1000 else ceil(monthly/50)*50
    pace = words["goals_pace"].format(month="₹"+money(min(ceil(p.left/100), monthly)*100),
                                      day="₹"+money(ceil(p.left/days/100)*100))
    when = words["date_short"].format(day=due.day, month=words[f"month_{month}"])
    name = untagged(p.name)
    q = words["convo_date"].format(name=name, date=when)
    pending = dict(ask="date", kind="edit", id=p.id, batch=p.batch, fields=dict(due=str(due)))
    return _step(PotStep(q, name + " · " + pace, waiting=pending))


def _which_pot(words, pots, amount):
    names = ", ".join(untagged(p.name) for p in pots[:3])
    q = words["convo_choice"].format(names=names, first=untagged(pots[0].name) + " + ₹" + money(amount))
    return _step(PotStep(q, waiting=dict(ask="destination", choices=[[p.id, p.batch] for p in pots],
                                         kind="put", fields=dict(amount=amount))))


def _pot(store, owner, today, lang, turns, kind, amount=None):
    words = strings(lang)
    pots = store.pots(owner, today)
    ref = latest(turns, "pot")
    if kind == "put" and amount:
        choices = _in_focus(turns, pots) if ref else pots
        # "Add 10 to it" right after an expense may be about the expense.
        if len(choices) > 1 or choices and "entries" in subject(turns):
            return _which_pot(words, choices, amount)
    p = next((p for p in pots if [p.id, p.batch] == ref), None)
    if not p:
        return ask(words, "pots_clarify")
    if kind == "plan":
        return _plan(p, amount, today, words)
    fields = dict(amount=amount) if amount else {}
    return _step(_finish(dict(kind=kind, id=p.id, batch=p.batch, fields=fields), pots, today, lang))


def explain(store, owner, sarvam, lang, raw):
    lookup = Lookup(date.fromisoformat(raw["start"]), date.fromisoformat(raw["end"]), raw["category"], raw["item"])
    start, end = lookup.start, lookup.end
    span = (end-start)+timedelta(1)
    since = start - min(span*4, start-date.min)
    rows = _asked_about(sarvam, store, owner, store.entries_between(owner, since, end), lookup, lang)
    named = _by_item([e for e in rows if e.day >= start])
    if not named:
        return Understood([], None, lookup)
    lines = [f"{untagged(name)} · ₹{money(value)}." for name, value in named[:3]]
    if any(e.day < start-span*3 for e in rows):
        avg = round(sum(e.amount_paise for e in rows if e.day < start)/400)*100
        lines.append(strings(lang)["convo_average"].format(amount=money(avg)))
    return _step(PotStep(answer=fit(lines)))


def _other(question, turns, hints):
    """"And chai?" after a finding: another one that was found, by its name and nothing more."""
    for number, name in latest(turns, "names") or ():
        for called in TEA if plain(name) in TEA else [name]:
            found = find_name(called, question)
            if found and tokens([question]) - tokens([found]) <= BESIDE:
                hints["pick"] = number
                return "other"


def _habit(said, turns, words, hints):
    about = subject(turns)
    if said in LIMITS:
        hints["limit"] = LIMITS[said]
        return "limit"
    if said in HOW_LONG and ("finding" in about or "try" in about):
        return "duration"
    if said in STATUS and "try" in about:
        return "status"
    if "finding" not in about:
        return None
    if said in MORE:
        return "more"
    if said in SKIP:
        return "skip"
    if said in WHY:
        return "why"
    if said == plain(words["hpage_try"]):
        return "start"
    return _other(said, turns, hints)


def _correction(store, owner, today, words, said, turns, hints):
    if said in REMOVE:
        last = turns[-1] if turns else {}
        return "remove" if last.get("pot") else _entries(store, owner, today, words, last.get("entries"), None, True)
    m = next((match for pattern in (*EDIT_IT, *EDIT)
              if (match := re.fullmatch(pattern.replace("#", MONEY), said))), None)
    if not m:
        return None
    amount, about = _amount("#", m[2]), subject(turns)
    if m[1] in IT:
        if "try" in about and amount and amount % 100 == 0 and amount <= 2800:
            hints["limit"] = amount // 100
            return "limit"
        return _entries(store, owner, today, words, about.get("entries"), amount)
    rows = [e for e in store.entries_between(owner, today, today) if plain(e.item) == m[1]]
    if rows:
        # One of another day may have been shown just now.
        rows = [e for e in _current(store, owner, today, about.get("entries"))
                if plain(e.item) == m[1] and e.day != today] + rows
        # Seven a week or seven rupees: with a habit in focus, so small a number may be either.
        if about.keys() & {"try", "finding"} and (amount or 0) <= 700:
            return ask(words)
        pots = store.pots(owner, today)
        alike = [p for p in pots if plain(p.name) == m[1]] or [p for p in _in_focus(turns, pots) if has_words(p.name, m[1])]
        versions = {i: v for t in turns for i, v in t.get("entries", [])}
        if any(e.id in versions and e.version != versions[e.id] for e in rows):
            return ask(words)
        return _entry(words, rows, amount, goal=next(iter(alike), None))


def _chosen(said, choices):
    """The one entry they called by its name or its price."""
    said = re.sub(r"^the ", "", said)
    found = [(number, version) for number, version, name, paise in choices
             if plain(name) == said or _amount("#", said) == paise]
    return found if len(found) == 1 else None


def _pending(store, owner, today, lang, text, said, pending):
    """A question that names what it will do. Yes, or one of the names, completes exactly that."""
    if pending["ask"] == "destination":
        pots = store.pots(owner, today)
        chosen = pending["choices"][0] if agreed(text) else next(
            ([p.id, p.batch] for p in pots if plain(p.name) == said), None)
        if chosen in pending["choices"]:
            return _step(_finish(dict(pending, id=chosen[0], batch=chosen[1]), pots, today, lang))
    if pending["ask"] == "entry":
        refs = [pending["choices"][0][:2]] if agreed(text) else _chosen(said, pending["choices"])
        rows = refs and _current(store, owner, today, refs)
        if rows:
            return Understood([Action("change", rows[0].id, None, pending["amount"], None, None)], None, None)
        return ask(strings(lang)) if refs else None


def _month(question, lang, words):
    months = {m for _, m in _named_months(question)}
    months.update(m for m in range(1, 13) if lang != "en-IN" and any(
        token.startswith(plain(words[f"month_{m}"])) for token in tokens([question])))
    return months.pop() if len(months) == 1 else None


def _date_wanted(question, asked):
    """Whether a month they name is the date of a goal. "How much in the month of June?" is about spending."""
    if BY.search(question):
        return asked or MONTHLY.search(question)
    return asked and len(tokens([question]) - BESIDE) == 1


def _item_asked(store, owner, today, question):
    """The one thing of the last days that they name, with nothing beside it but words such as "and" or "on"."""
    items = {plain(e.item): e.item for e in store.entries_between(owner, today-timedelta(14), today)}
    found = [item for item in items.values() if (called := find_name(item, question))
             and tokens([question]) - tokens([called]) <= BESIDE]
    return found[0] if len(found) == 1 else None


def _reading(store, owner, sarvam, lang, today, text, question, turns, hints):
    """Questions only. They may lean on the memory freely."""
    about = subject(turns)
    purchase = about.get("purchase")
    if purchase and (price := _amount(ALTERNATIVE, question)):
        return Understood([], None, None, goal=GoalRequest("afford", price=price, item=purchase["item"],
                                                           category=purchase["category"]))
    if question in STATUS and latest(turns, "pot"):
        return _pot(store, owner, today, lang, turns, "status")
    raw = latest(turns, "lookup")
    if not raw:
        return None
    if question in WHY and ("lookup" in about or "entries" in about):
        hints["lookup"] = raw
        return explain(store, owner, sarvam, lang, raw)
    said = tokens([question])
    if "?" in text and said & YESTERDAY_WORDS and said <= YESTERDAY_WORDS | BESIDE:
        day = today-timedelta(1)
        return Understood([], None, Lookup(day, day, raw["category"], raw["item"]))
    if "?" in text and "lookup" in about and len(said) <= 4 and (item := _item_asked(store, owner, today, question)):
        return Understood([], None, Lookup(date.fromisoformat(raw["start"]), date.fromisoformat(raw["end"]), None, item))


def follow_up(store, owner, sarvam, text, lang, today, turns, talk, hints):
    words = strings(lang)
    said = " ".join(plain(text).replace("’", "'").split()).strip(" .!।")
    question = said.rstrip("?").strip()
    pending = (talk or {}).get("pot") or {"ask": None}
    if done := _pending(store, owner, today, lang, text, said, pending):
        return done
    if habit := _habit(question, turns, words, hints):
        if habit == "limit" and "try" not in subject(turns):
            return ask(words)
        return "unclear" if "?" in text and habit in ("limit", "start") else habit
    if amount := _amount(PUT, said):
        return _pot(store, owner, today, lang, turns, "put", amount)
    correction = _correction(store, owner, today, words, said, turns, hints)
    if correction:
        return _pot(store, owner, today, lang, turns, "remove") if correction == "remove" else correction
    if _date_wanted(question, pending["ask"] == "date") and not re.search(r"\d", said) and latest(turns, "pot"):
        if month := _month(question, lang, words):
            return _pot(store, owner, today, lang, turns, "plan", month)
    return _reading(store, owner, sarvam, lang, today, text, question, turns, hints)
