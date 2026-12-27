from datetime import timedelta

import pytest

from app.rules import Action
from tests.test_bill_save import save as bill
from tests.test_goal_check import NOW, build, check  # noqa: F401
from tests.test_habits import URL, seed
from tests.test_habit_tries import later, read, start
from tests.test_pots import add, data
from tests.test_statement_api import save as statement


def buy(c, request="a", item="Swiggy", category="eating_out"):
    return data(c.post("/api/entries", json=dict(item=item, category=category, amount=30, request_id=request)))


def seen(c, nudge):
    return data(c.post(URL+f'/nudges/{nudge["id"]}/seen'))


@pytest.mark.parametrize("via", ["form", "bill", "statement"])
def test_first_after_then_silence(build, via):
    c = build(goal=False)
    seed(c)
    add(c)
    data(start(c))
    day = str(NOW.date())
    if via == "form":
        result = buy(c)
    elif via == "bill":
        result = bill(c, shop="Swiggy", category="eating_out", date=day)
    else:
        result = data(statement(c, [dict(item="Swiggy", category="eating_out", date=day, amount=15025, confirmed=True, source="a"*64)]))
    n = result["nudge"]
    assert set(n) == {"id", "kind", "try", "text"} and n["kind"] == "after" and n["try"]
    assert "Goa trip" in n["text"]
    seen(c, n)
    assert "nudge" not in buy(c, "b") and not read(c)["nudge"]


def test_biggest_after_and_off(build, monkeypatch):
    c = build(goal=False)
    seed(c)
    assert "nudge" not in buy(c, "other", "coffee")
    n = buy(c)["nudge"]
    assert not n["try"] and "Swiggy" in n["text"]
    later(monkeypatch, 1)
    data(c.patch(URL, json={"nudges": False}))
    assert not read(c)["nudges"] and "nudge" not in buy(c, "off")
    data(c.patch(URL, json={"nudges": True}))
    assert data(c.get("/api/week"))["habits"]["nudges"]
    assert c.patch(URL, json={"nudges": 1}).status_code == 422


def test_before_and_hard_week(build, monkeypatch):
    c = build(goal=False)
    seed(c)
    add(c)
    assert "nudge" not in data(check(c, 100, thing="Swiggy", category="health"))
    before = data(check(c, 100, thing="SWIGGY"))
    assert before["nudge"]["kind"] == "before" and "Goa trip" in before["nudge"]["text"]
    assert read(c)["expenses"] == 22
    seen(c, before["nudge"])
    assert "nudge" not in data(check(c, 100, thing="Swiggy"))
    later(monkeypatch, 1)
    buy(c, "h", "Doctor", "health")
    assert "nudge" not in buy(c) and "nudge" not in data(check(c, 100, thing="Swiggy"))


def test_day_even_before_today_has_entries(build):
    c = build(goal=False)
    store = c.app.state.store
    rows = [Action("add", None, "rice", 1000, "groceries", NOW.date()-timedelta(i)) for i in range(1, 21)]
    rows += [Action("add", None, "Uber", 14000, "local_travel", NOW.date()-timedelta(i)) for i in (7,14,21)]
    store.apply(1, rows, "day")
    n = read(c)["nudge"]
    assert n["kind"] == "day" and data(c.get("/api/week"))["habits"]["nudge"] == n
    seen(c, n)
    assert not read(c)["nudge"]


def test_end_even_when_unsure(build, monkeypatch):
    c = build(goal=False)
    seed(c)
    data(start(c))
    later(monkeypatch, 7)
    n = read(c)["nudge"]
    assert n["kind"] == "end" and n["try"] and "?" in n["text"]
    seen(c, n)
    assert not read(c)["nudge"]
    later(monkeypatch, 8)
    assert not read(c)["nudge"]


def test_import_of_last_month_is_not_current_spending(build):
    c = build(goal=False)
    rows = [dict(date=f"2026-11-{i:02}", item="Swiggy", category="eating_out", amount=31000,
                 source=f"{i:064x}", confirmed=True) for i in range(1, 26)]
    saved = data(statement(c, rows))
    assert len(saved["changes"]) == 25 and "nudge" not in saved
    assert not read(c)["ready"] and read(c)["expenses"] == 0


def test_previous_hard_week_silences_an_empty_monday(build, monkeypatch):
    c = build(goal=False)
    seed(c)
    buy(c, "school", "fees", "school_tuition")
    later(monkeypatch, 2)
    assert "nudge" not in data(check(c, 200, thing="Swiggy"))


def test_price_and_weekday_of_a_possible_purchase_are_todays(build):
    c = build(goal=False)
    seed(c, 0)
    rows = [Action("add", None, n, 5000, "eating_out", NOW.date()-timedelta(i*3+j+1))
            for i,n in enumerate(["coffee", "cake", "pizza", "tea"]) for j in range(3)]
    c.app.state.store.apply(1, rows, "small")
    data(start(c))
    assert "nudge" not in data(check(c, 200, thing="coffee"))
    assert data(check(c, 100, thing="coffee"))["nudge"]["try"]


def test_before_an_optional_subscription_but_never_a_bill(build):
    c = build(goal=False)
    seed(c, 0)
    rows = [Action("add", None, "Netflix", 49900, "other", NOW.date()-timedelta(i)) for i in (18, 48, 78)]
    c.app.state.store.apply(1, rows, "stream")
    assert read(c)["findings"][0]["kind"] == "same"
    assert "nudge" not in data(check(c, 499, thing="Netflix", category="recharge_internet"))
    n = data(check(c, 499, thing="Netflix", category="other"))["nudge"]
    assert "₹500" in n["text"] and n["kind"] == "before"
