from datetime import date, timedelta
from random import Random

import pytest

from app.entries import Entry
from app.i18n import LANGUAGES
from app.habit_sums import analyse, label, total
from app.rules import Action
from tests.test_goal_check import NOW, build  # noqa: F401
from tests.test_pots import data, add

TODAY = date(2027, 1, 9)
URL = "/api/habits"


def expense(age, amount=10000, name="Swiggy", category="eating_out"):
    return Entry(age, 1, name, amount, category, TODAY - timedelta(age), False, 1)


def cover():
    return [expense(i, 1, "rice", "groceries") for i in range(0, 28, 2)]


def report(entries):
    from app.habits import page
    return page(entries, [], TODAY, "en-IN")


def test_window_and_sparse():
    assert report([])["missing"] == {"expenses": 10, "days": 14}
    rows = [expense(i) for i in range(10)]
    assert report(rows)["missing"] == {"expenses": 0, "days": 5}
    assert not report(rows + [expense(28), expense(-1)])["findings"]
    assert report(rows + [expense(14)])["ready"]
    assert not report([expense(i) for i in [0, 1, 2, 3, 4, 27]*2])["ready"]
    assert report([expense(i) for i in range(28, 59)])["expenses"] == 0


def test_paise_aliases_order_and_rise():
    rows = [expense(i, price, name) for i, price, name in [
        (27, 10000, "SWIGGY"), (20, 10001, "Swiggy"), (13, 10004, "स्विगी"), (0, 30000, "Swiggy")]]
    result = report(rows + cover() + [expense(28), expense(30)])
    f, = result["findings"]
    assert f["weeks"] == [100, 100.01, 100.04, 300] and f["rising"]
    assert f["name"] == "Swiggy" and f["total"] == 600.05 and f["saves"] == 210
    assert analyse(rows+cover(), TODAY)[2][0].saves == 21432
    assert result["could_free"] == 210
    assert f["id"] == report([expense(i) for i in range(4)] + cover())["findings"][0]["id"]
    sparse = [expense(i) for i in [0, 1, 2, 3, 4, 5, 6, 21, 22, 23]] + [expense(0, 90000)]
    assert not report(sparse)["findings"][0]["rising"]


@pytest.mark.parametrize("category,name", [
    ("health", "Swiggy"), ("local_travel", "bus"), ("gifts_shaadi", "cake"), ("family_support", "chai"),
    ("eating_out", "beer"), ("chai_snacks", "cigarettes"), ("eating_out", "Swiggy Instamart"),
    ("clothes_shopping", "school uniform"), ("entertainment", "puja"), ("local_travel", "Uber hospital")])
def test_no_suggestion(category, name):
    assert not report(cover() + [expense(i, 20000, name, category) for i in range(12)])["findings"]


def test_recurring_and_well_need_evidence():
    old = [expense(i, 20000, "Uber", "local_travel") for i in (28, 35, 42, 55)]
    same = [expense(i, p, "Netflix", "other") for i, p in [(2, 10000), (29, 10500), (62, 9500)]]
    assert not report(cover() + old[:-1] + same[:2])["findings"]
    a, b, *rest = report(cover() + old + same)["findings"]
    assert (a["kind"], a["saves"], a["count"]) == ("same", 100, 3)
    assert b["kind"] == "well" and b["saves"] == 0
    for age in (55, 63, 100):
        assert not report(cover() + same[:2] + [expense(age, 10000, "Netflix", "other")])["findings"]


def test_disjoint_day_and_small():
    rows = [expense(i, 15000, "Ola", "local_travel") for i in (0, 7, 14)]
    rows += [expense(i, 6000, name) for i, name in enumerate(
        ["tea", "tea", "cake", "cake", "chips", "chips", "pizza", "pizza", "chai", "chai", "tea"], 1)]
    result = report(cover() + rows + [expense(i, 5000) for i in range(28)])
    often, small, day = result["findings"]
    assert often["kind"] == "often"
    assert day["weekday"] == 6 and day["usual"] == {"day": 177.5, "other": 75}
    assert day["saves"] == 110 and small["kind"] == "small" and small["saves"] == 200
    assert result["could_free"] == 1060


def test_many_books_against_slow_groups():
    rng = Random(36)
    for _ in range(350):
        rows = [expense(rng.randrange(-2, 44), rng.randrange(10001, 50000), rng.choice(
            ["chai", "coffee", "samosa", "cake", "chips", "pizza", "tea", "burger"])) for _ in range(rng.randrange(90))]
        now = [e for e in rows if 0 <= (TODAY-e.day).days < 28]
        expected = []
        for name in sorted({e.item for e in now}):
            prices = sorted(e.amount_paise for e in now if e.item == name)
            n = len(prices)
            if n >= 4:
                median = (prices[n//2] + prices[(n-1)//2])//2
                expected.append((median*(n//2)*30//28, name, sum(prices)))
        result = report(rows + cover())
        assert result["expenses"] == len(now)+14
        findings = result["findings"]
        assert len(findings) <= 6
        raw = [f for f in analyse(rows + cover(), TODAY)[2] if f.kind == "often"]
        assert all((f.saves, label(f.rows), total(f.rows)) in expected for f in raw)
        assert [f.saves for f in raw] == [x[0] for x in sorted(expected, reverse=True)[:len(raw)]]
        assert all(f["saves"] % 10 == 0 for f in findings)
        assert result["could_free"] == sum(round(f["saves"]*100) for f in findings)//1000*10


def seed(client, count=8):
    rows = cover() + [expense(i+1, 15025) for i in range(count)]
    return client.app.state.store.apply(1, [
        Action("add", None, e.item, e.amount_paise, e.category, NOW.date() - (TODAY-e.day)) for e in rows], "seed")[0]


def test_contract_week_undo_and_example(build, make):
    c = build(goal=False)
    assert make().get(URL).status_code == 401
    for language in LANGUAGES:
        example = data(c.get(URL + "/example", params={"language": language}))
        assert example["example"] and example["goal"]["name"]
        if language == "en-IN":
            assert example["goal"]["name"] == "Goa trip"
        assert 60 <= example["expenses"] <= 70 and example["findings"]
    assert data(c.get(URL))["expenses"] == 0
    batch = seed(c)
    add(c, target=9000, by="2027-03-26")
    page = data(c.get(URL))
    assert set(page) == set("ready missing expenses could_free goal findings try done nudge nudges where grid grid_from weekday path ask_goal emergency so_far days_detail".split())
    assert page == data(c.get("/api/week"))["habits"]
    assert page["goal"]["sooner"] is None and page["goal"]["percent"] == 21
    assert set(page["findings"][0]) == set("id kind name count total saves weeks rising weekday usual title text path_gain yearly".split())
    data(c.post(f"/api/batches/{batch}/undo"))
    assert not data(c.get(URL))["ready"]


def test_a_costly_weekday_must_stand_out_even_beside_frequent_purchases():
    rows = [expense(i, 15000, "Ola", "local_travel") for i in (0, 7, 14)]
    rows += [expense(i, 90000) for i in range(28)]
    assert [f["kind"] for f in report(cover()+rows)["findings"]] == ["often"]


def test_four_monthly_payments_allow_only_one_stray():
    rows = [expense(i, 30001, "Netflix", "entertainment") for i in (0, 33, 66, 99)]
    rows += [expense(32, 40000, "Netflix", "entertainment")]
    f, = report(cover()+rows)["findings"]
    assert f["kind"] == "same" and f["count"] == 4 and f["saves"] == 300 and f["total"] == 1200.04
    assert not report(cover()+rows+[expense(68, 40000, "Netflix", "entertainment")])["findings"]
