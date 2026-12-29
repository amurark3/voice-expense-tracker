"""The calculations behind the month view, run in Node because that is where the page's language is at home."""
import json
import re
import shutil
import subprocess

import pytest

from app.i18n import HINGLISH, LANGUAGES, strings
from app.recording import REACH
from tests.test_page import STATIC, words
from tests.test_page_parts import run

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


def cells(today="2026-12-31", month="2026-12", **amounts):
    days = [{"date": f"{month}-{day[1:]}", "amount": amount} for day, amount in amounts.items()]
    return js("sums.calendar({ month, days, today })", days=days, month=month, today=today)


@needs_node
def test_a_place_for_every_day_of_the_month():
    found = cells("2026-02-10", "2026-02", d03=50, d10=200)
    assert len(found) == 28
    assert found[2] == {"date": "2026-02-03", "number": 3, "amount": 50, "level": 4, "future": False}
    assert (found[3]["amount"], found[3]["level"]) == (0, 0)
    assert (found[9]["level"], found[9]["future"], found[10]["future"]) == (4, False, True)
    assert all(day["level"] == 0 for day in cells("2026-02-10", "2024-02"))


@needs_node
def test_one_rent_day_does_not_leave_the_others_pale():
    found = cells(d01=100, d02=200, d03=300, d04=400, d05=26000)
    assert [day["level"] for day in found[:5]] == [1, 2, 3, 4, 4]


@needs_node
def test_bars_share_one_scale_with_the_month_before():
    amounts = [{"category": c, "amount": a} for c, a in (("a", 100.5), ("b", 50))]
    found = js("sums.shares(amounts, { b: 20100, c: 9 })", amounts=amounts)
    assert found == [dict(category="a", amount=10050, then=0, part=0.5, thenPart=0),
                     dict(category="b", amount=5000, then=20100, part=pytest.approx(5000 / 20100), thenPart=1)]
    assert js("sums.shares(amounts, null)", amounts=amounts)[0] == dict(category="a", amount=10050, then=None, part=1, thenPart=0)


@needs_node
@pytest.mark.parametrize("lowest,highest,lines", [
    (100, 1932600, [0, 1000000, 2000000]), (0, 1, [0, 1]), (5000, 41000, [0, 25000, 50000]),
    # Rent on the first of both months: what came after it is what there is to see.
    (2600000, 3400000, [2400000, 2800000, 3200000, 3600000])])
def test_lines_of_the_chart(lowest, highest, lines):
    assert js("sums.gridLines(a, b)", a=lowest, b=highest) == lines


@needs_node
def test_day_marks_make_room_for_the_important_ones():
    assert js("sums.marks(31, [])") == [1, 8, 15, 22, 29]
    assert js("sums.marks(31, [28])") == [1, 8, 15, 22, 28]
    assert js("sums.marks(28, [6])") == [1, 6, 15, 22]
    assert js("[sums.weekStart('2026-12'), sums.weekStart('2026-11')]") == [2, 0]


@needs_node
def test_a_list_that_was_cut_is_noticed():
    entries = [{"amount": 0.1}, {"amount": 0.2}]
    assert js("[sums.isCut(entries, 0.3), sums.isCut(entries, 0.31)]", entries=entries) == [False, True]


@needs_node
def test_the_earliest_day_outside_the_main_list():
    dates = ["2026-12-11", "2026-12-10", "2026-12-24"]
    assert js("[sums.beyondList(dates, '2026-12-25'), sums.beyondList(['2026-12-14'], '2026-12-25')]",
              dates=dates) == ["2026-12-10", None]


def test_the_server_sends_all_of_last_week_on_any_day():
    """On a Sunday, the last day of a week, the Monday of the week before is 13 days back."""
    assert REACH.days >= 13


PAGE = ("chart.js", "month.js", "monthbars.js", "monthline.js", "monthpage.js", "format.js")


def test_every_word_of_the_month_exists():
    text = "".join((STATIC / name).read_text(encoding="utf-8") for name in PAGE)
    used = set(re.findall(r"'(mpage_[a-z_]+)'", text)) | set(re.findall(r"\b(?:t|fill|stepTo)\([^()]*?'([a-z_]+_[a-z_]+)'", text))
    compared = {f"mpage_{which}{kind}" for which in ("", "whole_") for kind in ("more", "less", "same")}
    assert {"mpage_ahead_since", "saved_under"} <= used
    assert used | compared <= set(words())
    assert {key for key in words() if key.startswith("mpage_")} <= used | compared  # none is left over


@pytest.mark.parametrize("code", LANGUAGES)
def test_the_month_in_every_language(code):
    english, own = strings("en-IN"), strings(code)
    for key in (key for key in english if key.startswith("mpage_")):
        assert sorted(re.findall(r"{\w+}", own[key])) == sorted(re.findall(r"{\w+}", english[key])), key
        assert code == "en-IN" or code == HINGLISH and key in ("mpage_months_short", "mpage_weekdays") or own[key] != english[key], key
    assert (len(own["mpage_months_short"].split(" ")), len(own["mpage_weekdays"].split(" "))) == (12, 7)


@needs_node
def test_only_english_puts_an_ending_on_a_day():
    script = (f"import {{ dayNumber }} from {json.dumps((STATIC / 'format.js').as_uri())};"
              f"import {{ useWords }} from {json.dumps((STATIC / 'i18n.js').as_uri())};"
              "globalThis.document = { documentElement: {}, querySelectorAll: () => [] };"
              "const all = (code) => { useWords(code, {}); return [1, 2, 3, 11, 13, 21, 22, 30].map(dayNumber); };"
              "console.log(JSON.stringify([all('en-IN'), all('hi-IN')]));")
    done = subprocess.run(["node", "--input-type=module", "--eval", script], capture_output=True, text=True, timeout=20)
    assert json.loads(done.stdout) == [["1st", "2nd", "3rd", "11th", "13th", "21st", "22nd", "30th"],
                                       ["1", "2", "3", "11", "13", "21", "22", "30"]], done.stderr


@pytest.mark.parametrize("code", LANGUAGES)
def test_buttons_of_the_month_are_short(code):
    for key in ("clear_filter", "add_on_day", "two_days_ago", "see_that_month", "show_fewer"):
        assert len(strings(code)[key]) <= 32, key


@needs_node
def test_the_line_below_a_calendar_adds_up_what_was_bought_twice(tmp_path):
    rows = [["Chai", 20.5], ["Rent", 900], ["Chai", 20], ["Milk", 66], ["Auto", 30]]
    assert run(tmp_path, "dayline.js", {"dom.js": "export const el = null;", "format.js": "export const rupees = null;",
                                        "labels.js": "export const nameNode = null;"}, f"""
      report(part.dearest({json.dumps(rows)}.map(([item, amount]) => ({{ item, amount }}))));
    """) == {"total": 1036.5, "top": [{"item": "Rent", "amount": 900}, {"item": "Milk", "amount": 66}, {"item": "Chai", "amount": 40.5}]}
