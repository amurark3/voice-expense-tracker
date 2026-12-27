"""What is said about a habit must be true of a book that is days old, and the same on every page."""
from datetime import timedelta

import pytest

from app.i18n import LANGUAGES, strings
from tests.test_goal_check import NOW, build  # noqa: F401
from tests.test_habit_tries import later, read, start
from tests.test_habits import URL, cover, expense, report, seed
from tests.test_pots import add, data


def buy(c, request, item="Swiggy"):
    return data(c.post("/api/entries", json=dict(item=item, category="eating_out", amount=150.25, request_id=request)))


def test_a_book_that_has_just_begun_does_not_rise():
    young = [expense(i, 1, "rice", "groceries") for i in range(0, 22, 2)]
    orders = [expense(i, 40000) for i in (0, 1, 3, 5, 8, 12)]
    found = report(young+[expense(21, 1, "rice", "groceries")]+orders)["findings"][0]
    assert found["kind"] == "often" and not found["rising"] and "₹0" not in found["title"]
    assert report(cover()+orders)["findings"][0]["rising"]


def test_one_big_purchase_is_not_a_costly_weekday():
    orders = [expense(i, 10000) for i in (2, 9, 16)]
    assert report(cover()+orders)["weekday"] == expense(2).day.isoweekday()
    shoes = expense(4, 180000, "shoes", "clothes_shopping")
    assert report(cover()+orders+[shoes])["weekday"] is None


@pytest.mark.parametrize("ages,missing", [
    ((1,), dict(days=13, expenses=9)),              # the morning after the first expense
    ((3, 2), dict(days=11, expenses=8)),            # a day without an expense still passes
    (tuple(range(2, 16)), dict(days=0, expenses=1)),  # long enough, once something is added today
])
def test_the_days_left_count_down_every_morning(ages, missing):
    assert report([expense(age) for age in ages])["missing"] == missing


def test_a_nudge_in_a_try_counts_as_the_try_does(build, monkeypatch):
    c = build(goal=False)
    seed(c)
    limit = data(start(c))["limit"]
    for n in range(1, int(limit)+2):
        later(monkeypatch, n-1)
        text = buy(c, f"n{n}")["nudge"]["text"]
        trial = read(c)["try"]
        assert trial["count"] == n
        assert ("Skip" in text) == (n >= limit), text
        assert (trial["title"]+"." if n < limit else f"That’s {n} ") in text


@pytest.mark.parametrize("language", LANGUAGES)
def test_an_ended_try_is_not_told_as_if_it_went_on(build, monkeypatch, language):
    c = build(goal=False)
    seed(c)
    data(start(c))
    for n in range(4):
        later(monkeypatch, n)
        buy(c, f"e{n}")
    data(c.put("/api/settings", json=dict(language=language)))
    going = read(c)["try"]["title"]
    later(monkeypatch, 7)
    trial, words = read(c)["try"], strings(language)
    assert trial["state"] == "missed" and trial["title"] != going
    assert trial["title"] == words["habits_ended"].format(name="Swiggy", count=trial_figure(words, trial["count"]),
                                                          limit=trial_figure(words, trial["limit"]))


def trial_figure(words, n):
    from app.habit_text import figure
    return figure(words, int(n))


def test_a_week_nobody_wrote_down_claims_no_count(build, monkeypatch):
    c = build(goal=False)
    seed(c)
    trial = data(start(c))
    later(monkeypatch, 7)
    assert read(c)["try"]["title"] == "Swiggy"
    data(c.patch(URL+f"/tries/{trial['id']}", json=dict(answer="missed")))
    assert read(c)["try"]["title"] == "Swiggy"


def test_what_is_bought_again_and_again_is_told_before_it_is_a_habit():
    rows = [expense(i, 4000, "chai", "chai_snacks") for i in (1, 2, 4)] + [expense(3, 90000, "shoes", "clothes_shopping")]
    page = report(rows)
    assert not page["ready"] and page["so_far"] == "chai · 3 times, ₹120 in all"
    assert report([expense(1)])["so_far"] is None
    assert report([expense(i, 50000, "medicine", "health") for i in range(4)])["so_far"] is None
    assert report(cover()+[expense(i) for i in range(8)])["so_far"] is None


def test_an_old_book_says_when_it_was_last_used(build, monkeypatch):
    c = build(goal=False)
    assert data(c.get("/api/week")).get("last_expense") is None
    buy(c, "old")
    assert data(c.get("/api/week")).get("last_expense") is None
    later(monkeypatch, 150)
    assert data(c.get("/api/week"))["last_expense"] == str(NOW.date())


def test_a_saving_beyond_what_the_first_goal_needs_says_where_the_rest_could_go(build):
    c = build(goal=False)
    seed(c)
    add(c, name="Birthday", target=300, by=str(NOW.date()+timedelta(60)), saved=0)
    goal = read(c)["goal"]
    assert goal["percent"] is None and goal["beyond"] == {}
    data(c.post("/api/goals", json=dict(name="Vietnam", target=90000, by=str(NOW.date()+timedelta(200)), request_id="v")))
    beyond = read(c)["goal"]["beyond"]
    assert beyond["name"] == "Vietnam" and 0 < beyond["amount"] <= read(c)["could_free"] - 140
