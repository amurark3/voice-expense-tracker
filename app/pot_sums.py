"""Exact ratios between whole paise and days. Round only at the API boundary."""
from dataclasses import dataclass
from datetime import date, timedelta
from fractions import Fraction
from math import ceil

from app.gullak import Standing, month_end


@dataclass(frozen=True)
class Pot:
    id: int
    name: str
    icon: str
    target: int
    due: date | None
    monthly: int | None
    started: date
    pinned: int
    batch: int
    saved: int
    put: int
    since: date | None
    fixed: bool

    @property
    def left(self):
        return self.target - self.saved


@dataclass(frozen=True)
class Progress:
    state: str
    rate: Fraction | None
    ready: date | None
    needs: int
    short: int = 0


def later(day: date | None, count: int) -> date | None:
    if day and count <= (date.max - day).days:
        return day + timedelta(days=count)
    return None


def progress(p: Pot, today: date) -> Progress:
    if p.left <= 0:
        return Progress("reached", None, today, 0)
    if not p.due:
        age = (today - p.since).days if p.since else 0
        rate = Fraction(p.saved, age) if age >= 14 and p.saved else Fraction(p.monthly or 0, 30)
        return Progress("no_date", rate or None, later(today, ceil(p.left / rate)) if rate else None, 0)
    elapsed = max(0, (today - p.started).days)
    remaining = (p.due - today).days
    late = remaining <= 0 or p.saved * (p.due - p.started).days < p.target * elapsed
    pace = Fraction(p.saved, elapsed) if elapsed and p.saved else None
    rate = Fraction(p.left, remaining) if remaining > 0 else pace
    needs = min(p.left, ceil(rate * ((month_end(today) - today).days + 1))) if remaining > 0 else p.left
    # On day zero there is only a plan. After that, project actual net savings,
    # including a zero pace, independently of the rate required to meet the date.
    ready = later(today, ceil(p.left / pace)) if pace else None if late else p.due
    state = "late" if late else "on_track" if elapsed or p.saved else "new"
    short = max(0, _gap(p, today))
    return Progress(state, rate, ready, needs, short)


def _gap(p, today):
    """Signed so that an existing lead absorbs some or all of a purchase."""
    remaining = (p.due - today).days
    elapsed = (today - p.started).days
    if remaining <= 0:
        return p.left
    return p.left - p.saved * remaining // elapsed if elapsed > 0 else 0


def suggested(pots, today):
    """Default to the combined requirement of the dated pots, never an automatic change."""
    return sum(progress(p, today).needs for p in pots if p.due)


def ordered(pots: list[Pot]) -> list[Pot]:
    return sorted(pots, key=lambda p: (-p.pinned, p.due or date.max, p.id))


def first(pots: list[Pot]) -> Pot | None:
    return next((p for p in ordered(pots) if p.left > 0), None)


def uncovered(price, now):
    room = max(0, min(now.room, now.left_today)) if now else 0
    return max(0, price - room)


def impact(p: Pot, price: int, now: Standing | None, today: date) -> dict:
    part, plan = uncovered(price, now), progress(p, today)
    short = max(0, _gap(p, today) + part) if p.due else 0
    remaining = (p.due - today).days if p.due else 0
    more = None
    if p.fixed and remaining > 0:
        more = ceil(Fraction(short * 30, remaining)) if part else 0
    days = None if p.fixed or not plan.rate else ceil(part / plan.rate)
    start = None if p.fixed else plan.ready
    end = later(start, days) if days is not None else None
    share = round(100 * part / p.target, 2) if part and not plan.rate else None
    return {"id": p.id, "name": p.name, "fixed": p.fixed, "by": p.due and p.due.isoformat(), "days": days if part else 0,
            "from": start and start.isoformat(), "to": end and end.isoformat(), "share": share,
            "more_a_month": more / 100 if more is not None else None, "short": short / 100}
