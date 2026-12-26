"""The savings goal as the page shows it and as its form changes it."""
from datetime import date

from app.errors import ApiError
from app.goal_talk import State, how_it_goes, note, running
from app.goals import GoalChange
from app.gullak import Goal, Standing, day_by_day, is_possible, month_end, new_goal, standing, with_saving
from app.rules import InvalidAction, paise_of


def _rupees(paise: int | None) -> float | None:
    return None if paise is None else paise / 100


def _numbers(goal: Goal) -> dict:
    return {"saving": _rupees(goal.saving), "money": _rupees(goal.money)}


def _view(now: Standing, days) -> dict:
    goal = now.goal
    return {**_numbers(goal), "first": goal.first.isoformat(), "last": goal.last.isoformat(), "over": now.is_over,
            "holds": _rupees(now.holds), "safe": _rupees(now.safe), "spent": _rupees(now.spent),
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
            "note": note(state, today), "invite": state is None, "until": month_end(today).isoformat(), "again": _numbers(now.goal) if now and now.is_over else None}


def planned_change(state: State, saving: float, money: float | None, today: date) -> GoalChange | None:
    """The change the form asks for. The same money as before means that only the amount to save is new."""
    wanted, has, now = paise_of(saving), paise_of(money), running(state, today)
    if now and has in (None, now.goal.money):
        if wanted == now.goal.saving:
            return None
        plan, days, has = with_saving(now.goal, wanted), state[1], None
    elif has is None:
        raise InvalidAction("money")
    else:
        plan, days = new_goal(has, wanted, today), {}
    if not is_possible(plan, days, today):
        raise ApiError("goal_too_big")
    return GoalChange(today, wanted, has)
