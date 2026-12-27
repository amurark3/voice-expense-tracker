import re

import pytest

from app.habits import example
from app.i18n import LANGUAGES, placeholders, strings
from tests.test_habits import report, cover, expense
from tests.test_goal_check import build  # noqa: F401
from tests.test_habits import seed
from tests.test_pots import data
from tests.calls import write


@pytest.mark.parametrize("code", LANGUAGES)
def test_example_story_and_every_phrase(code):
    local = strings(code)
    for key, text in strings("en-IN").items():
        if key.startswith(("habits_", "hpage_")):
            assert sorted(placeholders(text)) == sorted(placeholders(local[key]))
            if code != "en-IN":
                assert not re.search("[a-zA-Z]", re.sub(r"{\w+}", "", local[key]))
    book = example(code)
    fs = book["findings"]
    assert len(fs) >= 5 and {"small", "day", "well"} <= {f["kind"] for f in fs}
    assert book["weekday"] == 6 and any(f["weekday"] == 6 for f in fs)
    assert fs[0]["rising"] and fs[0]["weeks"] == [420, 610, 780, 980]
    assert fs[0]["name"] == local["habits_sample"].split("/")[3]
    assert all(f["saves"] % 10 == 0 for f in fs)
    assert sum(f["saves"] for f in fs) == book["could_free"]
    if code == "en-IN":
        assert fs[0]["title"] == "Swiggy went from ₹420 to ₹980 a week"
        assert "about ₹" in fs[0]["text"]


def test_exact_evidence_rounded_lines_and_year():
    result = report(cover()+[expense(i*3+3, 15025, n) for i in range(8) for n in ("coffee", "tea", "cake")])
    assert result["could_free"] == 1930 == sum(f["saves"] for f in result["findings"])
    for f in result["findings"]:
        assert f["total"] == 1202 and f["yearly"] == 12*f["saves"]
        assert "8 times in 4 weeks" in f["title"]
        assert not re.search(r"₹[\d,]+\.\d", f["text"])


def test_tell_me_what_is_missing_without_zeroes(build):
    c = build(goal=False)
    assert "two weeks" in data(write(c, "Where can I save?"))["answer"]
    seed(c, 0)
    assert not data(write(c, "What are my habits?", "again"))["question"]
