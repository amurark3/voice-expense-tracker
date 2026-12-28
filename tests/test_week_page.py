"""This week by itself: seven days from Monday, its own entries, and last week apart from them."""
import json
import re
import subprocess

import pytest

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
