"""What is said about a savings goal. Code does every sum and writes every sentence."""
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass, replace
from datetime import date, timedelta

from app.goal_request import GoalRequest
from app.goals import GoalChange
from app.gullak import (
    Days, Goal, Outcome, Standing, buying, is_possible, month_end, new_goal, standing, with_saving)
from app.i18n import strings
from app.pot_page import comparison
from app.pot_sums import suggested
from app.store import Entry
from app.summary import EVERYDAY
from app.wording import fit, money, sentence

State = tuple[Goal, Days] | None
# Only here may he advise against something. For any other spending, such as medicine or fees, he gives the numbers.
OPTIONAL = {"chai_snacks", "eating_out", "clothes_shopping", "personal_care", "entertainment", "home_items", "trips"}
# How far back to look for what someone usually spends, and how much there must be to call it usual.
USUAL_DAYS, LEAST_DAYS, LEAST_WRITTEN = 28, 14, 7
VERDICTS = {"today": "goal_can", "daily": "goal_can_but", "nothing": "goal_better_not", "takes": "goal_cannot", "beyond": None}


# With less than this part of today's share for each day to come, he advises against it.
FAR_LESS = 4


@dataclass(frozen=True)
class Step:
    """What a request leads to: a question, or an answer with or without a change."""
    question: str | None = None
    answer: str | None = None
    change: GoalChange | None = None
    which_entry: bool = False  # the question is whether an entry is meant
    waiting: GoalRequest | None = None  # what is known while the question is open
    offer: int | None = None


def _day(day: date, words: dict[str, str]) -> str:
    return words["date_short"].format(day=day.day, month=words[f"month_{day.month}"])


def _say(words: dict[str, str], key: str, until: date | None = None, **paise: int) -> str:
    dates = {"date": _day(until, words)} if until else {}
    return sentence(words[key], {name: money(amount) for name, amount in paise.items()}, **dates)


def running(state: State, today: date) -> Standing | None:
    """How the goal stands, or None when there is none for today."""
    return standing(*state, today) if state and state[0].first <= today <= state[0].last else None


def left(now: Standing) -> tuple[str, dict[str, int]]:
    """What today still allows: which text says it, and the amounts in it."""
    if now.is_used_up:
        return ("used_up", {"amount": now.safe}) if now.safe else ("all_gone", {})
    if now.left_today < 0 and now.tomorrow is not None:
        return "over", {"amount": -now.left_today, "daily": now.tomorrow}
    return "left", {"amount": max(0, now.left_today)}


def note(state: State, today: date) -> dict | None:
    """The same for the slip, which writes the amounts in the page's own way. Nothing without a goal for today."""
    now = running(state, today)
    if now is None:
        return None
    which, amounts = left(now)
    return {"text": f"goal_slip_{which}", "amounts": {name: paise / 100 for name, paise in amounts.items()}}


def _left(now: Standing, words: dict[str, str]) -> str:
    """The same to be read aloud."""
    which, amounts = left(now)
    return _say(words, f"goal_{which}", now.goal.last, **amounts)


def _ended(now: Standing, words: dict[str, str]) -> str:
    if now.holds == now.goal.saving:
        return _say(words, "goal_reached", saving=now.goal.saving)
    return _say(words, "goal_partly", amount=now.holds, saving=now.goal.saving) if now.holds else words["goal_none_left"]


def how_it_goes(state: State, language: str, today: date) -> str:
    words = strings(language)
    if state is None:
        return f"{words['goal_none']} {words['goal_invite']}"
    now = standing(*state, today)
    if now.is_over:
        return f"{_ended(now, words)} {words['goal_next']}"
    if now.is_used_up:
        return _left(now, words)
    full = (_say(words, "goal_holds", amount=now.holds, saving=now.goal.saving) if today > now.goal.first
            else words["goal_empty"])
    return f"{full} {_left(now, words)}"


def _setting(request: GoalRequest, state: State, words: dict[str, str], today: date, pots) -> Step:
    now, until = running(state, today), month_end(today)
    saving = request.saving or (now.goal.saving if now and request.money else None)
    reserved = sum(p.put for p in pots)
    if saving is None and request.money and (amount := suggested(pots, today)):
        plan = replace(new_goal(request.money, amount, today), reserved=reserved)
        if is_possible(plan, {}, today):
            return Step(_say(words, "pots_offer", amount=amount), waiting=request, offer=amount)
    if saving is None:
        return Step(_say(words, "goal_ask_saving", until), waiting=request)
    if request.money is None and now is None:
        return Step(_say(words, "goal_ask_money", until), waiting=request)
    if request.money is None:
        planned, days, has = with_saving(now.goal, saving), state[1], now.goal.money - now.spent
    else:
        planned = replace(new_goal(request.money, saving, today), reserved=reserved)
        days, has = {}, request.money
    if not is_possible(planned, days, today):
        return Step(_say(words, "goal_too_big", money=max(0, has), saving=saving), waiting=replace(request, saving=None))
    after = standing(planned, days, today)
    # When today is over already, only what comes after it can still be spent.
    share = after.share if after.left_today >= 0 or after.tomorrow is None else after.tomorrow
    return Step(answer=_say(words, "goal_set", until, saving=saving, daily=share),
                change=GoalChange(today, saving, request.money))


def _numbers(result: Outcome, now: Standing, words: dict[str, str], advises: bool) -> str:
    if result.kind == "takes" and not advises:
        return _say(words, "goal_then_safe", amount=result.safe) if result.safe else words["goal_then_none_safe"]
    key = "goal_beyond" if result.kind == "beyond" else f"goal_then_{result.kind}"
    return _say(words, key, now.goal.last, amount=result.amount)


def _verdict(result: Outcome, now: Standing) -> str | None:
    if result.kind == "daily" and result.amount * FAR_LESS < now.share:
        return "goal_better_not"
    return VERDICTS[result.kind]


def _usual(entries: list[Entry], today: date) -> int | None:
    """What everyday things cost a day, or None when the book does not hold enough to tell."""
    if not entries:
        return None
    count = (today - min(e.day for e in entries)).days + 1
    if count < LEAST_DAYS or len({e.day for e in entries}) < LEAST_WRITTEN:
        return None
    return sum(e.amount_paise for e in entries if e.category in EVERYDAY) // count // 100 * 100 or None


def _without_goal(price: int, entries: list[Entry], words: dict[str, str], today: date) -> str:
    usual = _usual(entries, today)
    if usual is None:
        return f"{words['goal_not_sure']} {words['goal_offer']}"
    count = round(price / usual)
    compared = (sentence(words["goal_usual_days"], {"count": str(count)}) if count > 1
                else words["goal_usual_same" if price >= usual else "goal_usual_less"])
    return f"{_say(words, 'goal_usual', amount=usual)} {compared} {words['goal_offer']}"


def usual_since(today: date) -> date:
    return today - timedelta(USUAL_DAYS - 1)


def advice(request: GoalRequest, now: Standing) -> str | None:
    """Which text says whether to buy it, or None where only the numbers are given."""
    return _verdict(buying(now, request.price), now) if request.category in OPTIONAL else None


# A conversation remembers the thing but deliberately forgets its price. Pass the validated
# price to the current HTTP response alone, without saving it or parsing the transcript again.
_purchase: ContextVar[dict | None] = ContextVar("purchase", default=None)


@contextmanager
def current_purchase():
    found = {}
    token = _purchase.set(found)
    try:
        yield found
    finally:
        _purchase.reset(token)


def _affording(request: GoalRequest, state: State, entries: list[Entry], words: dict[str, str], today: date, pot) -> Step:
    if request.price is None:
        return Step(words["goal_ask_price"], waiting=request)
    now = running(state, today)
    if pot:
        _, answer = comparison(pot, request.price, now, today, words, request.item)
    elif now is None:
        return Step(answer=_without_goal(request.price, entries, words, today))
    else:
        result, verdict = buying(now, request.price), advice(request, now)
        answer = fit([*([words[verdict]] if verdict else []),
                      _numbers(result, now, words, request.category in OPTIONAL)])
    found = _purchase.get()
    if found is not None:
        found.update(answer=answer, order={"amount": request.price / 100, "thing": request.item, "category": request.category})
    return Step(answer=answer)


def called_off(language: str) -> Step:
    return Step(answer=strings(language)["goal_never_mind"])


def which_gullak(item: str, language: str) -> Step:
    """Whether to remove the goal or a gullak that they bought."""
    return Step(question=sentence(strings(language)["goal_which"], item=item), which_entry=True)


def respond(request: GoalRequest, state: State, entries: list[Entry], language: str, today: date, pot=None, pots=()) -> Step:
    """entries: those since usual_since(), needed only to say whether something can be afforded without a goal."""
    words = strings(language)
    if request.kind == "set":
        return _setting(request, state, words, today, pots)
    if request.kind == "afford":
        return _affording(request, state, entries, words, today, pot)
    if request.kind == "remove" and state:
        return Step(answer=words["goal_removed"], change=GoalChange(today))
    return Step(answer=how_it_goes(state, language, today))
