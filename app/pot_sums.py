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

    @property
    def left(self):
        return self.target - self.saved


@dataclass(frozen=True)
class Progress:
    state: str
    rate: Fraction | None
    ready: date | None
    needs: int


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
    if late:
        return Progress("late", rate, later(today, ceil(p.left / pace)) if pace else None, needs)
    return Progress("on_track" if elapsed or p.saved else "new", rate, p.due, needs)


def suggested(pots, today):
    """Default to the combined requirement of the dated pots, never an automatic change."""
    return sum(progress(p, today).needs for p in pots if p.due)


def ordered(pots: list[Pot]) -> list[Pot]:
    return sorted(pots, key=lambda p: (-p.pinned, p.due or date.max, p.id))


def first(pots: list[Pot]) -> Pot | None:
    return next((p for p in ordered(pots) if p.left > 0), None)


def impact(p: Pot, price: int, now: Standing | None, today: date) -> dict:
    room = max(0, min(now.room, now.left_today)) if now else 0
    part, plan = max(0, price - room), progress(p, today)
    days = ceil(part / plan.rate) if plan.rate else None if part else 0
    to = later(plan.ready, days) if days is not None else None
    return {"id": p.id, "name": p.name, "days": days, "from": plan.ready and plan.ready.isoformat(),
            "to": to and to.isoformat(), "share": round(100 * part / p.target, 2) if days is None else None}
