"""Finish a habits turn under the same list and conversation locks as every other turn."""
from datetime import timedelta

from app.entries import week_data
from app.habit_sums import analyse, estimates
from app.habit_text import cash, figure, missing_text
from app.habit_tries import by_date, plan_for, show, start, title, update
from app.habit_words import large, purpose
from app.habits import finding
from app.i18n import strings
from app.pot_sums import first
from app.pots import PotChange
from app.wording import grouped_money


def _offer(f, words, plan):
    if f.kind == "day":
        return words["habits_offer_day"].format(name=title(plan, words), limit=cash(words, plan["limit"]))
    return words["habits_offer"].format(name=title(plan, words), limit=figure(words, plan["limit"]))


def _reply(result, answer):
    return dict(result, answer=answer), None, None


def _which(result, words, now):
    """A small amount may be a goal or an expense. The next words are read with this question before them."""
    fields = purpose(result["transcript"]) or large(result["transcript"])
    question = words["habits_which"].format(name=fields["name"], amount=grouped_money(fields["target"]))
    messages = [dict(role="user", content=result["transcript"]), dict(role="assistant", content=question)]
    return (dict(result, kind="ask", question=question),
            dict(at=now.isoformat(), question=question, messages=messages, asked=1, meant=fields), None)


def _create(store, db, owner, request, result, today, fields, words):
    if store._batch(db, owner, request):
        return _reply(result, words["habits_unchanged"])
    change = PotChange(today, "create", None, fields)
    batch = store._apply(db, owner, [], request, change, replacing_answer=True)
    answer = words["pots_create"].format(name=fields["name"], amount=grouped_money(fields["target"]))
    return dict(result, kind="saved", answer=answer), None, batch


def _status(db, owner, today, intent, result, current, days, words, pot, prefs):
    view = current and show(current, days, today, words, pot, prefs)
    if not view or intent == "stop" and view["state"] != "running":
        return _reply(result, words["habits_none"])
    if intent == "stop":
        update(db, owner, today, current, days, answer="stopped")
        view = show(current, days, today, words, pot, prefs)
    return _reply(dict(result, attempt=view), view["title"] + ". " + view["text"])


def finish(store, db, owner, request, result, today, context):
    intent, offer, language, now = context
    words = strings(language)
    if intent == "decline":
        return _reply(result, words["goal_never_mind"])
    if intent in ("unclear", "expired"):
        return _reply(result, words["habits_unchanged"])
    if intent == "which":
        return _which(result, words, now)
    if intent == "goal":
        return _create(store, db, owner, request, result, today, offer, words)
    pots, entries, tries, prefs = week_data(db, owner, today-timedelta(99), today)
    days, pot = by_date(entries), first(pots)
    current = tries[0] if tries else None
    if intent in ("stop", "status"):
        return _status(db, owner, today, intent, result, current, days, words, pot, prefs)
    count, missing, findings = analyse(entries, today)
    if missing:
        return _reply(result, missing_text(words, missing, count))
    if not findings:
        return _reply(result, words["habits_no_pattern"])
    f = estimates(findings)[0]
    shown = finding(f, words, pot, today)
    answer = shown["title"] + ". " + shown["text"]
    running = current and not current["answer"] and (today-current["start"]).days < 7
    plan = plan_for(f) if not running and f.kind not in ("same", "well") else None
    proposed = dict(plan=plan, day=str(today), previous=current and current["id"], finding=shown,
                    goal_question=not pot, pot=pot and pot.id)
    if intent == "purpose":
        if not pot and f.saves and offer == proposed:
            fields = dict(purpose(result["transcript"]), monthly=f.saves)
            return _create(store, db, owner, request, result, today, fields, words)
        return _reply(result, words["habits_unchanged"])
    if intent == "start" and plan and offer == proposed:
        attempt = start(db, owner, today, entries, tries, f.id, request)
        view = show(attempt, days, today, words, pot)
        return _reply(dict(result, attempt=view), view["title"] + ". " + view["text"])
    result = dict(result, habit=shown)
    if not pot and f.saves:
        question = words["habits_next" if pots else "habits_question"]
    elif plan:
        question = _offer(f, words, plan)
    else:
        return _reply(result, answer)
    return (dict(result, kind="ask", answer=answer, question=question),
            dict(at=now.isoformat(), question=question, habit=proposed, asked=1, messages=[]), None)
