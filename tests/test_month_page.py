"""The calculations behind the month view, run in Node because that is where the page's language is at home."""
import json
import re
import shutil
import subprocess

import pytest

from app.i18n import LANGUAGES, strings
from app.recording import REACH
from tests.test_page import STATIC, words

SUMS = STATIC / "sums.js"
needs_node = pytest.mark.skipif(not shutil.which("node"), reason="Node is not installed")


def js(expression, **values):
    """The value of an expression that may use everything sums.js exports."""
    script = (f"import * as sums from {json.dumps(SUMS.as_uri())};"
              f"const {{{', '.join(['_', *values])}}} = {json.dumps({'_': 0, **values})};"
              f"console.log(JSON.stringify({expression}));")
    done = subprocess.run(["node", "--input-type=module", "--eval", script], capture_output=True, text=True, timeout=20)
    assert done.returncode == 0, done.stderr
    return json.loads(done.stdout)


@needs_node
@pytest.mark.parametrize("month,by,expected", [
    ("2026-12", 1, "2027-01"), ("2026-01", -1, "2025-12"), ("2026-03", -1, "2026-02"), ("0099-01", -1, "0098-12")])
def test_months_follow_each_other(month, by, expected):
    assert js("sums.shiftMonth(month, by)", month=month, by=by) == expected


@needs_node
def test_days_follow_each_other():
    assert js("[sums.shiftDay('2026-03-01', -1), sums.shiftDay('2026-12-31', 1)]") == ["2026-02-28", "2027-01-01"]


@needs_node
def test_a_column_for_every_day_of_the_month():
    days = [{"date": "2026-02-03", "amount": 50}, {"date": "2026-02-10", "amount": 200}]
    found = js("sums.columns({ month: '2026-02', days, today: '2026-02-10' })", days=days)
    assert len(found) == 28
    assert found[2] == {"date": "2026-02-03", "number": 3, "amount": 50, "part": 0.25, "future": False}
    assert found[3] == {"date": "2026-02-04", "number": 4, "amount": 0, "part": 0, "future": False}
    assert (found[9]["part"], found[9]["future"], found[10]["future"]) == (1, False, True)


@needs_node
def test_a_month_without_spending_has_flat_columns():
    found = js("sums.columns({ month: '2024-02', days: [], today: '2026-02-10' })")
    assert len(found) == 29 and all(day["part"] == 0 for day in found)


@needs_node
def test_shares_are_of_the_total_and_bars_of_the_largest():
    amounts = [{"category": c, "amount": a} for c, a in (("a", 9990), ("b", 5), ("c", 5))]
    found = js("sums.shares(amounts, 10000)", amounts=amounts)
    assert [one["percent"] for one in found] == [">99%", "<1%", "<1%"]
    assert found[0]["part"] == 1 and found[1]["part"] == pytest.approx(5 / 9990)
    assert js("sums.shares([{ category: 'a', amount: 0.01 }], 0.01)")[0]["percent"] == "100%"
    third = [{"category": c, "amount": 1} for c in "abc"]
    assert [one["percent"] for one in js("sums.shares(third, 3)", third=third)] == ["33%"] * 3


@needs_node
@pytest.mark.parametrize("found,expected", [
    (dict(month="2026-12", total=100.1, previous=100), {"key": "than_more", "amount": 0.1}),
    (dict(month="2026-12", total=60, previous=100), {"key": "than_less", "amount": 40}),
    (dict(month="2026-12", total=100, previous=100), {"key": "than_same", "amount": 0}),
    (dict(month="2026-11", total=60, previous=100), {"key": "than_whole_less", "amount": 40}),
    (dict(month="2026-12", total=60, previous=None), None),
    (dict(month="2026-12", total=0, previous=100), None)])
def test_the_comparison_with_the_month_before(found, expected):
    assert js("sums.comparison(found)", found={"last": "2026-12", **found}) == expected


@needs_node
def test_day_marks_make_room_for_the_important_ones():
    assert js("sums.marks(31, [])") == [1, 8, 15, 22, 29]
    assert js("sums.marks(28, [])") == [1, 8, 15, 22]
    assert js("sums.marks(31, [16, 2])") == [2, 8, 16, 22, 29]


@needs_node
def test_a_list_that_was_cut_is_noticed():
    entries = [{"amount": 0.1}, {"amount": 0.2}]
    assert js("[sums.isCut(entries, 0.3), sums.isCut(entries, 0.31)]", entries=entries) == [False, True]


@needs_node
def test_the_earliest_day_outside_the_main_list():
    dates = ["2026-12-11", "2026-12-10", "2026-12-24"]
    assert js("[sums.beyondList(dates, '2026-12-25'), sums.beyondList(['2026-12-11'], '2026-12-25')]",
              dates=dates) == ["2026-12-10", None]


def test_the_page_knows_how_far_back_the_main_list_goes():
    days = re.search(r"LIST_DAYS = (\d+);", SUMS.read_text(encoding="utf-8"))
    assert int(days.group(1)) == REACH.days


def test_every_word_of_the_month_exists():
    text = "".join((STATIC / name).read_text(encoding="utf-8") for name in ("chart.js", "month.js", "monthpage.js"))
    used = set(re.findall(r"\b(?:t|fill|stepTo)\([^()]*?'([a-z_]+_[a-z_]+)'", text))
    compared = {f"than_{which}{kind}" for which in ("", "whole_") for kind in ("more", "less", "same")}
    chosen = {"two_days_ago", "nothing_this_month", "nothing_that_month", "see_that_month", "previous_day", "next_day"}
    assert {"most_on_day", "saved_under"} <= used
    assert used | compared | chosen <= set(words())


@pytest.mark.parametrize("code", LANGUAGES)
def test_buttons_of_the_month_are_short(code):
    for key in ("open_month", "back", "whole_month", "add_on_day", "two_days_ago", "see_that_month", "show_fewer"):
        assert len(strings(code)[key]) <= 32, key
