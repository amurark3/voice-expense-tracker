"""Finish a habits turn under the same list and conversation locks as every other turn."""
from datetime import timedelta

from app.chat_memory import latest
from app.entries import week_data
from app.habit_sums import analyse, estimates, median
from app.habit_text import cash, figure, missing_text
from app.habit_tries import by_date, plan_for, show, start, title, update
from app.habit_words import purpose
from app.habits import finding, name_of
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


def _create(store, db, owner, request, result, today, f, words):
    fields = purpose(result["transcript"])
    if not fields or store._batch(db, owner, request):
        return _reply(result, words["habits_unchanged"])
    change = PotChange(today, "create", None, dict(fields, monthly=f.saves))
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
    intent, offer, language, now, turns, hints = context
    words = strings(language)
    if intent == "decline":
        return _reply(result, words["goal_never_mind"])
    if intent in ("unclear", "expired"):
        return _reply(result, words["habits_unchanged"])
    pots, entries, tries, prefs = week_data(db, owner, today-timedelta(99), today)
    days, pot = by_date(entries), first(pots)
    current = tries[0] if tries else None
    if intent == "duration":
        end = (current["start"] if current and not current["answer"] else today) + timedelta(6)
        return _reply(result, words["hpage_running"] + " · " + words["date_short"].format(
            day=figure(words, end.day), month=words[f"month_{end.month}"]))
    if intent == "limit":
        limit = hints["limit"]
        prior = latest(turns, "try")
        if not (current and prior and prior["id"] == current["id"] and prior["limit"] == current["limit"]
                and current["kind"] == "often" and current["usual"] > limit and not current["answer"]
                and (today-current["start"]).days < 7):
            return _reply(result, words["habits_unchanged"])
        hints["was"] = {"limit": current["limit"]}
        update(db, owner, today, current, days, limit=limit)
        intent = "status"
    if intent in ("stop", "status"):
        return _status(db, owner, today, intent, result, current, days, words, pot, prefs)
    count, missing, findings = analyse(entries, today)
    if missing:
        return _reply(result, missing_text(words, missing, count))
    if not findings:
        return _reply(result, words["habits_no_pattern"])
    findings = estimates(findings)
    previous = latest(turns, "finding")
    f = next((f for f in findings if f.id == previous), findings[0])
    if intent == "other":
        f = next((f for f in findings if f.id == hints["pick"]), None)
        if not f:
            return _reply(result, words["habits_no_pattern"])
    elif intent == "more":
        if len(findings) < 2:
            return _reply(result, words["habits_no_pattern"])
        f = findings[(findings.index(f)+1) % len(findings)]
    elif intent == "look":
        f = findings[0]
    hints["names"] = [[f.id, name_of(f, words)] for f in findings]
    return _finding(store, db, owner, request, result, today, context, f, words, pot, pots, current, entries, tries, days)


def _finding(store, db, owner, request, result, today, context, f, words, pot, pots, current, entries, tries, days):
    intent, offer, language, now, turns, hints = context
    shown = finding(f, words, pot, today)
    answer = shown["title"] + ". " + shown["text"]
    if intent == "skip" and f.kind == "often":
        answer = shown["title"] + ". " + words["convo_skip"].format(amount=cash(words, 2*median(f.rows)))
    if intent == "why" and f.weeks:
        answer = shown["title"] + ". " + " · ".join("₹"+cash(words, n) for n in f.weeks) + ". " + shown["text"]
    running = current and not current["answer"] and (today-current["start"]).days < 7
    plan = plan_for(f) if not running and f.kind not in ("same", "well") else None
    proposed = dict(plan=plan, day=str(today), previous=current and current["id"], finding=shown,
                    goal_question=not pot, pot=pot and pot.id)
    if intent == "purpose":
        if not pot and f.saves and offer == proposed:
            return _create(store, db, owner, request, result, today, f, words)
        return _reply(result, words["habits_unchanged"])
    if intent == "start" and plan and offer == proposed:
        hints["was"] = {"limit": None}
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
