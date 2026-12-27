"""The savings goal as the page shows it and as its form changes it."""
from dataclasses import replace
from datetime import date

from app.errors import ApiError
from app.goal_request import GoalRequest
from app.goal_talk import State, advice, how_it_goes, note, respond, running, usual_since
from app.goals import GoalChange
from app.gullak import Goal, Standing, buying, day_by_day, is_possible, month_end, new_goal, standing, with_saving
from app.i18n import strings
from app.pot_page import comparison
from app.pot_sums import first
from app.rules import CATEGORIES, InvalidAction, own_category, paise_of
from app.wording import plain


def _rupees(paise: int | None) -> float | None:
    return None if paise is None else paise / 100


def _numbers(goal: Goal) -> dict:
    return {"saving": _rupees(goal.saving), "money": _rupees(goal.money)}


def _view(now: Standing, days) -> dict:
    goal = now.goal
    return {**_numbers(goal), "first": goal.first.isoformat(), "last": goal.last.isoformat(), "over": now.is_over,
            "holds": _rupees(now.holds), "safe": _rupees(now.safe), "spent": _rupees(now.spent),
            "until_end": _rupees(max(0, now.room)),
            "today": None if now.is_over else {"share": _rupees(now.share), "spent": _rupees(now.spent_today),
                                               "left": _rupees(now.left_today)},
            "tomorrow": _rupees(now.tomorrow),
            "days": [{"date": day.isoformat(), "spent": _rupees(spent), "share": _rupees(share), "kept": spent <= share}
                     for day, spent, share in day_by_day(goal, days, now.today)]}


def goal_view(state: State, language: str, today: date) -> dict:
    """until is the day a new goal would run to. The numbers of one that is over are offered for the next.

    note says what is left for today, and invite whether to offer the first gullak, with the text goal_invite."""
    now = standing(*state, today) if state else None
    return {"goal": now and _view(now, state[1]), "text": how_it_goes(state, language, today),
            "note": note(state, today), "invite": state is None, "until": month_end(today).isoformat(),
            "again": _numbers(now.goal) if now and now.is_over else None}


def planned_change(state: State, saving: float, money: float | None, today: date,
                   fresh: bool = False, reserved: int = 0) -> GoalChange | None:
    """The change the form asks for. The same money as before means that only the amount to save is new, unless they
    start afresh: then the money is what they have now, whatever was spent before."""
    wanted, has, now = paise_of(saving), paise_of(money), running(state, today)
    if now and not fresh and has in (None, now.goal.money):
        if wanted == now.goal.saving:
            return None
        plan, days, has = with_saving(now.goal, wanted), state[1], None
    elif has is None:
        raise InvalidAction("money")
    else:
        plan, days = replace(new_goal(has, wanted, today), reserved=reserved), {}
    if not is_possible(plan, days, today):
        raise ApiError("goal_too_big")
    return GoalChange(today, wanted, has)


def _category(store, list_id: int, thing: str | None, category: str | None, entries) -> str | None:
    """As the page says, or as the same thing was filed before. Without either he gives only the numbers."""
    if category:
        return category if category in CATEGORIES else own_category(category, store.customs(list_id))
    same = next((e for e in entries if thing and plain(e.item) == plain(thing)), None)
    return store.learned(list_id).get(thing.casefold(), same and same.category) if thing else None


def _left(now: Standing) -> dict:
    return {"today": _rupees(max(0, now.left_today)), "tomorrow": _rupees(now.tomorrow),
            "until_end": _rupees(max(0, now.room)), "goal": _rupees(now.safe)}


def purchase_check(store, list_id: int, language: str, today: date, amount: float, thing: str | None,
                   category: str | None) -> dict:
    """What a purchase would do to the goal. It only reads, so nothing is bought by asking."""
    price, state = paise_of(amount), store.goal(list_id)
    entries = store.entries_between(list_id, usual_since(today), today)
    request = GoalRequest("afford", price=price, item=thing, category=_category(store, list_id, thing, category, entries))
    now, text = running(state, today), respond(request, state, entries, language, today).answer
    pot = first(store.pots(list_id, today))
    effect = None
    if pot:
        effect, text = comparison(pot, price, now, today, strings(language), thing)
    if now is None:
        return {"goal": effect, "price": _rupees(price), "kind": "no_goal", "advice": None, "text": text, "now": None, "after": None,
                "takes": 0, "too_much_by": 0}
    goal, days = state
    after = standing(goal, {**days, today: days.get(today, 0) + price}, today)
    result = buying(now, price)
    return {"goal": effect, "price": _rupees(price), "kind": result.kind, "advice": advice(request, now), "text": text,
            "now": _left(now), "after": _left(after), "takes": _rupees(now.safe - after.safe),
            "too_much_by": _rupees(result.amount if result.kind == "beyond" else 0)}
