"""Figures beside the reply, taken from the same entries and goal used for speech."""


def purchase(goal):
    return {"price": goal.price / 100, "item": goal.item}


def spending(lookup, entries):
    return {"start": lookup.start.isoformat(), "end": lookup.end.isoformat(), "category": lookup.category,
            "item": lookup.item, "total": sum(entry.amount_paise for entry in entries) / 100, "count": len(entries)}
