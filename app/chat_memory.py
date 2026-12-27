"""Bounded references, kept in the same transaction and version as the open question."""
from datetime import datetime, timedelta


def recent(data, now):
    return [t for t in (data or {}).get("_focus", ())
            if timedelta() <= now - datetime.fromisoformat(t["at"]) < timedelta(minutes=30)][-8:]


def latest(turns, key):
    return next((t[key] for t in reversed(turns) if key in t), None)


SUBJECTS = {"entries", "pot", "try", "purchase", "finding", "lookup"}
# Only for the turn itself.
_PASSING = {"revision", "greeting", "limit", "pick", "was"}


def subject(turns):
    """What was shown last. A turn of small talk shows nothing."""
    return next((t for t in reversed(turns) if t.keys() & SUBJECTS), {})


def extend(before, trace, result, batch, details, change, talk):
    now, language, hints = trace
    turns = recent(before, now)
    row = dict(at=now.isoformat(), kind=result["kind"], **{k: v for k, v in hints.items() if k not in _PASSING})
    if batch:
        if batch[1]:
            row["entries"] = [[c.after.id, c.after.version] for c in reversed(batch[1]) if c.after]
        if change and hasattr(change, "kind"):
            row["pot"] = [] if change.kind == "remove" else [change.id or batch[0], batch[0]]
        elif change:
            row["goal"] = batch[0]
        elif result.get("answer") and result["kind"] == "saved" and hints.get("intent") == "purpose":
            row["pot"] = [batch[0], batch[0]]
    if "spent" in details:
        row["lookup"] = {k: details["spent"][k] for k in ("start", "end", "item", "category")}
    if "purchase" in details:
        row["purchase"] = dict(item=details["purchase"]["item"], id=hints.get("id"), category=hints.get("category"))
    if "habit" in details:
        row["finding"] = details["habit"]["id"]
    if "try" in details:
        row["try"] = {k: details["try"][k] for k in ("id", "limit", "state", "finding")}
    return {**(talk or {"at": row["at"], "question": None, "_closed": True}), "_focus": turns[-7:] + [row]}
