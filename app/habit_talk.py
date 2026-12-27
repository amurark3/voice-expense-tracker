"""Finish a habits turn under the same list and conversation locks as every other turn."""
from datetime import timedelta

from app.entries import week_data
from app.habit_sums import analyse
from app.habit_tries import by_date, plan_for, show, start, title, update
from app.habits import finding
from app.i18n import strings
from app.pot_sums import first
from app.wording import grouped_money


def _offer(f, words, plan):
    if f.kind == "day":
        return words["habits_offer_day"].format(name=title(plan, words), limit=grouped_money(plan["limit"]))
    return words["habits_offer"].format(name=title(plan, words), limit=plan["limit"])


def _reply(result, answer):
    return dict(result, answer=answer), None


def finish(db, owner, request, result, today, context):
    intent, offer, language, now = context
    words = strings(language)
    if intent in ("unclear", "expired"):
        return _reply(result, words["habits_unchanged"])
    pots, entries, tries, _ = week_data(db, owner, today-timedelta(99), today)
    days, pot = by_date(entries), first(pots)
    current = tries[0] if tries else None
    view = current and show(current, days, today, words, pot)
    running = view and view["state"] == "running"
    if intent in ("stop", "status"):
        if not view or intent == "stop" and not running:
            return _reply(result, words["habits_none"])
        if intent == "stop":
            update(db, owner, today, current, days, answer="stopped")
            return _reply(result, words["habits_stopped"])
        return _reply(result, view["title"] + ". " + view["text"])
    _, missing, findings = analyse(entries, today)
    if missing:
        return _reply(result, words["habits_missing"].format(**missing))
    if not findings:
        return _reply(result, words["habits_no_pattern"])
    f = findings[0]
    shown = finding(f, words, pot, today)
    answer = shown["title"] + ". " + shown["text"]
    if running or f.kind in ("same", "well"):
        return _reply(result, answer)
    plan = plan_for(f)
    proposed = dict(plan=plan, day=str(today), previous=current and current["id"])
    if intent == "start" and offer == proposed:
        attempt = start(db, owner, today, entries, tries, f.id, request)
        view = show(attempt, days, today, words, pot)
        return _reply(result, view["title"] + ". " + view["text"])
    question = _offer(f, words, plan)
    return (dict(result, kind="ask", answer=answer, question=question),
            dict(at=now.isoformat(), question=question, habit=proposed, asked=1, messages=[]))
