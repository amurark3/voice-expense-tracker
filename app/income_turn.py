"""Answer or write inside end_turn, after checking the version and taking the list lock."""
from datetime import date

from app.i18n import strings
from app.income_book import prepare
from app.income_talk import _move
from app.money_month import for_question
from app.pot_page import _date
from app.wording import grouped_money, sentence


def _answer(db, owner, req, today, words):
    first = date.fromisoformat(req["month"])
    month = words["month_year"].format(month=words[f"month_{first.month}"], year=first.year)
    group = for_question(db, owner, first, today)
    if not group or not group["income"]:
        return sentence(words["income_none"], month=month)
    amount = group["income"] if req["op"] == "in" else group["stayed"]
    key = "short" if amount < 0 else req["op"]
    text = sentence(words["income_" + key], amount=grouped_money(abs(amount)), month=month)
    if not group["full"] or first == today.replace(day=1):
        text += " " + words["income_partial"]
    return text


def _confirmed(plan, words):
    before, row = plan.before, plan.row
    kind = words["money_" + (row.kind if row else before["kind"])]
    day = date.fromisoformat(row.date if row else before["day"])
    amount = grouped_money(row.amount if row else before["amount_paise"])
    key = "delete" if not row else "change" if before else "add"
    return sentence(words["income_" + key], kind=kind, date=_date(day, words), amount=amount)


def _ask(result, question, pending, now, asked):
    from app.recording import MAX_QUESTIONS
    if asked >= MAX_QUESTIONS:
        return dict(result, kind="gave_up"), None, None
    talk = dict(question=question, at=now.isoformat(), asked=asked+1, income=pending, messages=[])
    return dict(result, kind="ask", question=question), talk, None


def finish(store, db, owner, request_id, result, today, context):
    step, language, now, asked = context
    words, req = strings(language), step.request
    if step.question:
        return _ask(result, step.question, step.waiting, now, asked)
    if step.answer:
        return dict(result, answer=step.answer), None, None
    if req["op"] in ("in", "stayed"):
        answer = _answer(db, owner, req, today, words)
        return dict(result, answer=answer), dict(question=None, at=now.isoformat(), income_answer=True), None
    plan, issue = prepare(db, owner, today, req)
    if issue:
        pending = None
        if issue == "duplicate" and req["op"] == "add":
            pending = dict(request=req, move=_move(step.pot) if step.pot else None, ask="duplicate")
        else:
            issue = "which"
        return _ask(result, words["income_" + issue], pending, now, asked)
    batch = store._apply(db, owner, [], request_id, step.pot and step.pot.change, income=plan, replacing_answer=True)
    answer = _confirmed(plan, words)
    if step.pot:
        answer += " " + step.pot.answer
    return dict(result, kind="saved", answer=answer), None, batch
