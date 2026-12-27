"""Only the selection crosses this boundary. No statement or pending draft is persisted."""
from collections import defaultdict
from app.habit_nudges import with_nudge
from app.money_save import Selection, save_batch
from app.routes import _with_note
from app.summary import CAN_CUT


def _tip(entries):
    flexible = [entry for entry in entries if entry.category in CAN_CUT]
    if not flexible:
        return dict(plan=True, amount=sum(e.amount_paise for e in entries))
    groups = defaultdict(list)
    for entry in flexible:
        if entry.amount_paise <= 20000:
            groups[entry.item.casefold()].append(entry)
    if not groups:
        biggest = max(flexible, key=lambda e: e.amount_paise)
        return dict(item=biggest.item, count=1, amount=biggest.amount_paise)
    amounts = lambda group: sum(e.amount_paise for e in group)
    group = max(groups.values(), key=lambda g: (len(g), amounts(g)))
    return dict(item=group[0].item, count=len(group), amount=amounts(group))


def save(caller, body: Selection):
    view, changes = save_batch(caller, body)
    if changes and all(c.after for c in changes):
        view["tip"] = _tip([c.after for c in changes])
        return _with_note(caller, view)
    return with_nudge(caller, view)
