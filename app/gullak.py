"""The sums of a savings goal, in paise. A goal is the money someone has until a day, and what of it is to stay."""
from calendar import monthrange
from dataclasses import dataclass, replace
from datetime import date, timedelta

RUPEE = 100
Days = dict[date, int]  # what was spent on each day of a goal, without what was in the book when it was set


@dataclass(frozen=True)
class Goal:
    first: date
    last: date
    money: int  # all they had when it was set, with what they want to save
    saving: int
    after_entry: int = 0  # entries up to this number were in the book already, so that money was gone before
    batch: int = 0  # the change that made it what it is

    reserved: int = 0  # put into pots since it was set. What went in before was not part of the money they had left

    @property
    def to_spend(self) -> int:
        return self.money - max(self.saving, self.reserved)


@dataclass(frozen=True)
class Standing:
    """How a goal is going on one day."""
    goal: Goal
    today: date
    spent: int
    spent_today: int
    share: int  # what today may cost
    tomorrow: int | None  # what each day may cost from tomorrow on, None on the last day
    safe: int  # what of the goal is not spent
    holds: int  # what the gullak shows

    @property
    def is_over(self) -> bool:
        return self.today > self.goal.last

    @property
    def room(self) -> int:
        """What can still be spent without touching the goal. Below zero once it has been touched."""
        return self.goal.to_spend - self.spent

    @property
    def left_today(self) -> int:
        return self.share - self.spent_today

    @property
    def is_used_up(self) -> bool:
        return self.room <= 0 or self.left_today < 0 and self.tomorrow == 0


@dataclass(frozen=True)
class Outcome:
    """What a purchase would lead to, with the one number that says it."""
    kind: str  # today, daily, nothing, takes or beyond
    amount: int = 0
    safe: int = 0  # what of the goal would be left


def month_end(day: date) -> date:
    return day.replace(day=monthrange(day.year, day.month)[1])


def _whole(paise: int) -> int:
    return paise // RUPEE * RUPEE


def _a_day(paise: int, days: int) -> int:
    return _whole(max(0, paise) // days)


def _days_left(goal: Goal, day: date) -> int:
    """Including this day."""
    return (goal.last - day).days + 1


def _share(goal: Goal, days: Days, day: date) -> int:
    before = sum(paise for spent_on, paise in days.items() if spent_on < day)
    return _a_day(goal.to_spend - before, _days_left(goal, day)) if day <= goal.last else 0


def _from_tomorrow(goal: Goal, spent: int, today: date) -> int | None:
    return _a_day(goal.to_spend - spent, _days_left(goal, today) - 1) if today < goal.last else None


def _put_in(goal: Goal, today: date) -> int:
    """Each day that passes adds an equal part, so nothing is in it on the first day and everything on the last."""
    if today >= goal.last:
        # A goal of a single day is full only when that day is over.
        return goal.saving if today > goal.last or goal.first < goal.last else 0
    return _whole(goal.saving * max(0, (today - goal.first).days) // (goal.last - goal.first).days)


def standing(goal: Goal, days: Days, today: date) -> Standing:
    spent = sum(days.values())
    safe = min(goal.saving, max(0, goal.money - spent))
    return Standing(goal, today, spent, days.get(today, 0), _share(goal, days, today),
                    _from_tomorrow(goal, spent, today), safe, min(_put_in(goal, today), safe))


def buying(now: Standing, price: int) -> Outcome:
    """What is left once this much more is spent today."""
    left = now.goal.money - now.spent
    if price > left:
        return Outcome("beyond", price - max(0, left))
    safe = min(now.goal.saving, left - price)
    if price > now.room:
        return Outcome("takes", price - max(0, now.room), safe)
    if price <= now.left_today or now.tomorrow is None:
        # On the last day only the paise lost in rounding can lie between the share and what is left.
        return Outcome("today", max(0, now.left_today - price), safe)
    daily = _from_tomorrow(now.goal, now.spent + price, now.today)
    return Outcome("daily", daily, safe) if daily else Outcome("nothing", safe=safe)


def day_by_day(goal: Goal, days: Days, today: date) -> list[tuple[date, int, int]]:
    """Each day so far, with what was spent on it and what its share was."""
    count = (min(today, goal.last) - goal.first).days + 1
    past = [goal.first + timedelta(n) for n in range(count)]
    return [(day, days.get(day, 0), _share(goal, days, day)) for day in past]


def new_goal(money: int, saving: int, today: date) -> Goal:
    return Goal(today, month_end(today), money, saving)


def with_saving(goal: Goal, saving: int) -> Goal:
    """Another amount to save out of the same money."""
    return replace(goal, saving=saving)


def is_possible(goal: Goal, days: Days, today: date) -> bool:
    """Whether at least a rupee a day is left to live on."""
    return _a_day(goal.to_spend - sum(days.values()), _days_left(goal, today)) > 0
