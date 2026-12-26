"""The sums of a savings goal."""
from datetime import date, timedelta

import pytest

from app.gullak import Goal, buying, day_by_day, is_possible, month_end, new_goal, standing

FIRST = date(2026, 12, 1)
LAST = date(2026, 12, 31)


def rupees(number):
    return round(number * 100)


def goal(money=10_000, saving=2000, first=FIRST, last=LAST):
    return Goal(first, last, rupees(money), rupees(saving))


def on(day, spent=None, **numbers):
    """How it stands on a day of December, after spending rupees on days of the month."""
    days = {FIRST.replace(day=d): rupees(amount) for d, amount in (spent or {}).items()}
    return standing(goal(**numbers), days, FIRST.replace(day=day))


def test_the_first_day():
    now = on(1)
    # 8000 for 31 days is 258.06 a day, rounded down.
    assert (now.share, now.left_today, now.holds, now.safe) == (25_800, 25_800, 0, 200_000)
    assert now.tomorrow == rupees(266) and not now.is_used_up


def test_spending_today_leaves_the_share_of_today_as_it_is():
    now = on(1, {1: 100})
    assert (now.share, now.left_today, now.spent) == (25_800, 15_800, 10_000)


def test_what_was_not_spent_goes_to_the_days_that_follow():
    assert on(2).share == rupees(266) and on(31).share == rupees(8000)


def test_over_the_share():
    now = on(1, {1: 338})
    assert (now.left_today, now.tomorrow) == (rupees(-80), rupees(255))
    assert not now.is_used_up


@pytest.mark.parametrize("spent,safe,used_up", [(7999, 2000, False), (8000, 2000, True), (8600, 1400, True),
                                                (10_000, 0, True), (12_000, 0, True)])
def test_when_the_money_runs_out_part_of_the_goal_may_be_safe(spent, safe, used_up):
    now = on(31, {5: spent})
    assert (now.safe, now.is_used_up) == (rupees(safe), used_up)
    assert now.holds == rupees(safe) and now.share == rupees(max(0, 8000 - spent))


def test_too_little_for_a_rupee_a_day_counts_as_used_up():
    now = on(1, {1: 7990})
    assert now.room == rupees(10) and now.tomorrow == 0 and now.is_used_up


def test_the_gullak_fills_day_by_day_to_the_whole_goal():
    held = [on(day).holds for day in range(1, 32)]
    assert held[0] == 0 and held[-1] == rupees(2000) and held == sorted(held)
    assert held[15] == rupees(1000) and all(paise % 100 == 0 for paise in held)


@pytest.mark.parametrize("last", [28, 30, 31])
def test_whoever_stays_within_the_share_ends_with_the_whole_goal(last):
    planned = goal(last=FIRST.replace(day=last), money=9999.5, saving=1234.25)
    days = {}
    for number in range(last):
        today = FIRST + timedelta(number)
        days = {**days, today: standing(planned, days, today).share}
        now = standing(planned, days, today)
        assert now.left_today == 0 and now.safe == planned.saving and now.room >= 0
    assert now.holds == planned.saving


def test_the_gullak_never_shows_money_that_was_spent():
    for day in range(1, 32):
        for spent in range(0, 12_001, 750):
            now = on(day, {1: spent})
            assert 0 <= now.holds <= now.safe <= max(0, rupees(10_000 - spent))


def test_a_goal_set_on_the_last_day():
    one_day = goal(first=LAST)
    now = standing(one_day, {}, LAST)
    assert (now.share, now.tomorrow, now.holds) == (rupees(8000), None, 0)
    over = standing(one_day, {LAST: rupees(8600)}, LAST)
    assert over.is_used_up and over.safe == rupees(1400) and over.holds == 0
    after = standing(one_day, {LAST: rupees(100)}, LAST + timedelta(1))
    assert after.is_over and after.holds == rupees(2000)


@pytest.mark.parametrize("day,last", [
    (date(2026, 2, 1), 28), (date(2028, 2, 29), 29), (date(2026, 4, 30), 30), (date(2026, 12, 31), 31)])
def test_a_goal_runs_to_the_end_of_its_month(day, last):
    assert month_end(day) == day.replace(day=last) == new_goal(100, 10, day).last


def test_february():
    now = standing(new_goal(rupees(2900), rupees(100), date(2026, 2, 1)), {}, date(2026, 2, 1))
    assert now.share == rupees(100)


@pytest.mark.parametrize("spent,holds", [(0, 2000), (8000, 2000), (8000.5, 1999.5), (9500, 500), (11_000, 0)])
def test_after_the_end(spent, holds):
    now = standing(goal(), {FIRST: rupees(spent)}, LAST + timedelta(40))
    assert now.is_over and now.holds == rupees(holds) and now.share == 0 and now.tomorrow is None


@pytest.mark.parametrize("price,kind,amount", [
    (100, "today", 158), (258, "today", 0), (259, "daily", 258), (4000, "daily", 133), (7970, "daily", 1),
    (7971, "nothing", 0), (8000, "nothing", 0), (8600, "takes", 600), (10_000, "takes", 2000), (10_500, "beyond", 500)])
def test_buying(price, kind, amount):
    found = buying(on(1), rupees(price))
    assert (found.kind, found.amount) == (kind, rupees(amount))
    assert found.safe == (0 if kind == "beyond" else rupees(min(2000, 10_000 - price)))


def test_buying_when_the_gullak_was_touched_already():
    now = on(10, {5: 8600})
    assert (buying(now, rupees(400)).kind, buying(now, rupees(400)).amount) == ("takes", rupees(400))
    assert buying(now, rupees(400)).safe == rupees(1000)
    broke = on(10, {5: 12_000})
    assert (buying(broke, rupees(50)).kind, buying(broke, rupees(50)).amount) == ("beyond", rupees(50))


def test_buying_on_the_last_day():
    now = on(31, {5: 7000})
    assert (buying(now, rupees(300)).kind, buying(now, rupees(300)).amount) == ("today", rupees(700))
    assert buying(on(31, {5: 7000.5}), rupees(999.5)).kind == "today"
    assert buying(now, rupees(1001)).kind == "takes"


def test_day_by_day():
    rows = day_by_day(goal(), {FIRST: rupees(258), date(2026, 12, 2): rupees(300)}, date(2026, 12, 3))
    assert [(day.day, spent // 100, share // 100) for day, spent, share in rows] == [(1, 258, 258), (2, 300, 258), (3, 0, 256)]
    assert len(day_by_day(goal(), {}, LAST + timedelta(9))) == 31


@pytest.mark.parametrize("money,saving,possible", [(100, 100, False), (100, 200, False), (130, 100, False), (131, 100, True)])
def test_something_must_be_left_to_live_on(money, saving, possible):
    assert is_possible(goal(money, saving), {}, FIRST) is possible
