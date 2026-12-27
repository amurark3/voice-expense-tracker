"""Figures beside the reply, taken from the same entries and goal used for speech."""
from app.goal_page import _left
from app.goal_talk import running
from app.gullak import standing


def purchase(goal, state, today):
    card = {"price": goal.price / 100, "item": goal.item}
    now = running(state, today)
    if not now:
        return card
    plan, days = state
    after = standing(plan, {**days, today: days.get(today, 0) + goal.price}, today)
    return {**card, "now": _left(now), "after": _left(after)}


def spending(lookup, entries):
    return {"start": lookup.start.isoformat(), "end": lookup.end.isoformat(), "category": lookup.category,
            "item": lookup.item, "total": sum(entry.amount_paise for entry in entries) / 100, "count": len(entries)}
