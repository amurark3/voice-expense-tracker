from datetime import timedelta

from app.i18n import LANGUAGES, LATIN_LETTERS
from tests.test_goal_check import NOW, build  # noqa: F401
from tests.test_habits import URL, cover, expense, report, seed
from tests.test_habit_tries import read, later
from tests.test_pots import add, data


def test_choices_grid_is_chronological_and_where_includes_needs():
    entries = cover()+[expense(28, 20000), expense(27, 9001), expense(0), expense(7), expense(14),
                       expense(3, 100000, "medicine", "health")]
    page = report(entries)
    assert page["grid_from"] == "2026-12-13"
    assert page["grid"][0] == 90.01 and page["grid"][-1] == 100
    assert len(page["grid"]) == 28 and sum(page["grid"]) == 390.01
    assert page["weekday"] == 6
    # What can be kept comes first, however large the rest is.
    assert page["where"] == [dict(category="eating_out", amount=390.01, keep=210),
                             dict(category="health", amount=1000, keep=0),
                             dict(category="groceries", amount=.14, keep=0)]
    assert page["findings"][0]["path_gain"] is None
    assert report(cover())["weekday"] is None


def test_path_never_exceeds_target(build, monkeypatch):
    c = build(goal=False)
    seed(c)
    add(c, target=800, saved=100, monthly=300, by=str(NOW.date()+timedelta(30)))
    p = read(c)
    assert p["path"] == {"from": str(NOW.date()), "to": "2027-01-25", "target": 800,
                         "now": [100, 400], "with": [100, 800], "gain": 400}
    assert p["findings"][0]["path_gain"] == 400
    assert p == data(c.get("/api/week"))["habits"]


def test_path_needs_actual_pace_or_a_monthly_plan(build, monkeypatch):
    c = build(goal=False)
    seed(c)
    add(c, saved=140, by="2027-01-25", fixed=False)
    assert read(c)["path"] is None
    later(monkeypatch, 14)
    data(c.post("/api/entries", json=dict(item="Rice", amount=50, category="groceries", request_id="new")))
    path = read(c)["path"]
    assert path["now"] == [140, 300] and path["gain"] > 0
    assert path["gain"] == read(c)["findings"][0]["path_gain"]


def test_sample_chart_names_in_each_script(make):
    c = make()
    for lang in LANGUAGES:
        result = data(c.get(URL+"/example", params={"language": lang}))
        assert result["path"] and result["path"]["gain"] == result["findings"][0]["path_gain"]
        if lang not in LATIN_LETTERS:
            assert all(not f["name"].isascii() for f in result["findings"])
