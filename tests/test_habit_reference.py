"""Small independent specification. No production grouping, weekly slicing or money helpers."""
from dataclasses import replace
from datetime import timedelta
from random import Random

from app.habit_sums import analyse
from tests.test_habits import TODAY, expense, cover


def _slow(rows):
    now = [e for e in rows if TODAY-timedelta(27) <= e.day <= TODAY]
    repeated = [e for e in now if sum(r.item == e.item for r in now) > 1]
    free = list(repeated)
    expected = []
    for name in {e.item for e in repeated}:
        items = [e for e in repeated if e.item == name]
        prices = sorted(e.amount_paise for e in items)
        n = len(items)
        middle = (prices[(n-1)//2]+prices[n//2])//2
        value = (n//2)*middle*30//28
        if n >= 4 and value >= 5000:
            expected.append(value)
            for e in items:
                free.remove(e)
    for weekday in range(7):
        days = [TODAY-timedelta(i) for i in range(28) if (TODAY-timedelta(i)).weekday() == weekday]
        costs = [sum(e.amount_paise for e in repeated if e.day == day) for day in days]
        if costs.count(0) > 1:
            continue
        other = sum(e.amount_paise for e in repeated if e.day not in days)
        spare = sum(e.amount_paise for e in free if e.day in days)
        saved = min(spare, (sum(costs)*24-8*other)//24)
        if saved >= 5000:
            expected.append(saved)
            free = [e for e in free if e.day not in days]
    tiny = [e.amount_paise for e in free if e.amount_paise <= 10000]
    if len(tiny) >= 10 and sum(tiny) >= 15000:
        expected.append(sum(tiny)//3)
    return sorted(expected, reverse=True)[:6]


def test_random_mixed_books_keep_each_purchase_in_at_most_one_saving():
    rng = Random(20261226)
    for _ in range(400):
        rows = []
        for index in range(rng.randrange(1, 80)):
            price = rng.choice([1, 9999, 10000, 10001, rng.randrange(1, 40000)])
            age = rng.choice([rng.randrange(-2, 31), rng.randrange(4)*7])
            rows.append(replace(expense(age, price, "Cafe " + str(rng.randrange(15))), id=index+1))
        findings = analyse(rows+cover(), TODAY)[2]
        assert [f.saves for f in findings] == _slow(rows)
        ids = [e.id for f in findings for e in f.rows]
        assert len(ids) == len(set(ids))
