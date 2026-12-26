"""The one line the old account-keeper says about the gullak."""
from collections import Counter
from dataclasses import dataclass, replace
from datetime import date, timedelta

from app.goal_talk import State
from app.gullak import Standing, standing
from app.rules import week_start
from app.store import Entry
from app.story import LONGEST_TEASED, TREATS, Line
from app.summary import FREQUENT
from app.wording import money, plain, units, untagged

# How long after its end a goal is still spoken of, unless a new one is set before.
TOLD_FOR = timedelta(days=7)
# He speaks of "one less a day" only after this many days, all of which had the thing.
EVERY_DAY = 3


@dataclass(frozen=True)
class Cut:
    """One thing they bought this week, and what leaving it out brings until the goal ends."""
    part: str
    item: str
    paise: int


def _treats(entries: list[Entry], today: date) -> list[list[Entry]]:
    """What may be spoken of, all entries of one thing together."""
    found: dict[str, list[Entry]] = {}
    for entry in entries:
        name = untagged(entry.item)
        if week_start(today) <= entry.day <= today and entry.category in TREATS and name and units(name) <= LONGEST_TEASED:
            key = plain(entry.item)
            found = {**found, key: [*found.get(key, []), entry]}
    return list(found.values())


def _cut(entries: list[Entry], now: Standing) -> Cut | None:
    """What leaving it out brings: more to spend, or protection against a further loss from the gullak."""
    today, days_to_come, missing = now.today, (now.goal.last - now.today).days, now.goal.saving - now.safe
    treats = _treats(entries, today)
    if not treats or days_to_come < 1:
        return None
    often = max(treats, key=len)
    # Without something bought again and again, the dearest one brings the most.
    chosen = often if len(often) >= FREQUENT else max(treats, key=lambda one: sum(e.amount_paise for e in one) / len(one))
    each = max(100, sum(e.amount_paise for e in chosen) // len(chosen) // 100 * 100)
    item = Counter(e.item for e in chosen).most_common(1)[0][0]
    past = today.weekday() + 1
    if past >= EVERY_DAY and len({e.day for e in chosen}) == past:
        part, brings = "gullak_daily", each * days_to_come
    else:
        part, brings = "gullak_once", each
    return Cut(f"{part}_back", item, min(brings, missing, now.safe)) if missing else Cut(part, item, brings)


def gullak_line(state: State, entries: list[Entry], today: date, is_hard: bool) -> Line | None:
    """The part of the story, or None when there is no goal or nothing kind to say about it.

    is_hard: this week or the one before had an illness or the like, so there is no advice and no joy."""
    now = standing(*state, today) if state else None
    if now is None or not now.safe or today > now.goal.last + TOLD_FOR:
        return None
    amounts = {"amount": money(now.holds), "saving": money(now.goal.saving)}
    if now.is_over:
        if now.holds < now.goal.saving:
            return Line("gullak_partly", amounts)
        return Line("gullak_reached_gentle" if is_hard else "gullak_reached", {"saving": amounts["saving"]})
    if not now.holds:
        return Line("gullak_new")
    cut = None if is_hard else _cut(entries, now)
    if cut is None:
        return Line("gullak_holds", amounts)
    return Line(cut.part, {"amount": amounts["amount"], "extra": money(cut.paise)}, {"item": cut.item})


def with_shown_name(line: Line | None, names: dict[str, str]) -> Line | None:
    """The line with the item as the page shows it."""
    return line and replace(line, names={key: untagged(names.get(name, name)) or untagged(name)
                                         for key, name in line.names.items()})
