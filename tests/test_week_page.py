"""This week by itself: seven days from Monday, its own entries, and last week apart from them."""
import json
import re
import subprocess
from datetime import date
from types import SimpleNamespace

import pytest

from app.views import weeks_view
from tests.test_page import STATIC

ROWS = [{"date": d, "amount": a} for d, a in [
    ("2026-12-28", 380), ("2026-12-28", 40.5), ("2026-12-27", 225), ("2026-12-21", 60), ("2026-12-20", 999)]]


def week(today, rows=ROWS):
    script = (f"import {{ weekOf }} from {json.dumps((STATIC / 'sums.js').as_uri())};"
              f"console.log(JSON.stringify(weekOf({json.dumps(rows)}, '{today}')))")
    done = subprocess.run(["node", "--input-type=module", "-e", script], capture_output=True, text=True, timeout=20)
    assert done.returncode == 0, done.stderr
    return json.loads(done.stdout)


def test_on_monday_only_that_day_belongs_to_the_week():
    found = week("2026-12-28")
    assert [d["date"] for d in found["days"]][::6] == ["2026-12-28", "2027-01-03"]
    assert [d["amount"] for d in found["days"]] == [42050, 0, 0, 0, 0, 0, 0]
    assert [d["future"] for d in found["days"]] == [False] + [True] * 6
    assert [e["amount"] for e in found["thisWeek"]] == [380, 40.5]
    assert [e["amount"] for e in found["lastWeek"]] == [225, 60]  # not the Sunday two weeks back


def test_on_sunday_the_week_still_began_on_monday():
    found = week("2026-12-27", ROWS[2:])
    assert [d["date"] for d in found["days"]][::6] == ["2026-12-21", "2026-12-27"]
    assert [d["part"] for d in found["days"]][::6] == [60 / 225, 1]
    assert [e["amount"] for e in found["lastWeek"]] == [999]


def test_a_week_without_spending_has_no_bars():
    assert {d["part"] for d in week("2026-12-28", [])["days"]} == {0}


@pytest.mark.parametrize("sheet", ["desk.css", "week.css", "month.css"])
def test_no_style_puts_the_month_beside_the_week(sheet):
    assert not re.search(r'data-view="week"\][^{]*month', (STATIC / sheet).read_text())


def spent(*rows):
    return [SimpleNamespace(day=date.fromisoformat(day), amount_paise=amount) for day, amount in rows]


def test_the_weeks_of_the_month_are_whole_weeks_and_add_up():
    rows = spent(("2026-11-29", 900), ("2026-11-30", 100), ("2026-12-06", 200), ("2026-12-15", 50), ("2026-12-21", 70),
                 ("2026-12-22", 500), ("2026-12-28", 42050))
    found = weeks_view(rows, date(2026, 12, 28))
    assert found["weeks"] == [{"number": 1, "start": "2026-11-30", "amount": 3}, {"number": 2, "start": "2026-12-07", "amount": 0},
                              {"number": 3, "start": "2026-12-14", "amount": .5}, {"number": 4, "start": "2026-12-21", "amount": 5.7},
                              {"number": 5, "start": "2026-12-28", "amount": 420.5}]
    assert found["before"] == .7  # last Monday alone, not the Tuesday after it


def test_early_in_a_month_last_week_is_still_there_to_compare():
    found = weeks_view(spent(("2026-11-24", 100), ("2026-12-01", 300)), date(2026, 12, 1))
    assert [(w["number"], w["start"]) for w in found["weeks"]] == [(0, "2026-11-23"), (1, "2026-11-30")] and found["before"] == 1


def test_a_new_book_has_no_empty_weeks_before_it():
    assert [w["number"] for w in weeks_view(spent(("2026-12-28", 100)), date(2026, 12, 28))["weeks"]] == [5]
    assert weeks_view([], date(2026, 12, 28)) == {"weeks": [], "before": 0}
