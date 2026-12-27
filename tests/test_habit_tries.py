from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta

import pytest
from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app
from app.rules import Action
from app.store import Store
from tests.calls import BASE, join
from tests.fakes import FakeSarvam
from tests.test_goal_check import NOW, build  # noqa: F401
from tests.test_habits import URL, seed
from tests.test_pots import add, data, undo

TRIES = URL+"/tries"


def read(c):
    return data(c.get(URL))


def start(c, request="start", **kwargs):
    finding = read(c)["findings"][0]["id"]
    return c.post(TRIES, json=dict(finding=finding, request_id=request, **kwargs))


def later(monkeypatch, days):
    monkeypatch.setattr("app.guard.arrival", lambda: NOW+timedelta(days))


def week(c, n=4):
    actions = [Action("add", None, "milk", 1000, "milk_dairy", NOW.date()+timedelta(i+1)) for i in range(n)]
    return c.app.state.store.apply(1, actions, "milk")[0]


def test_try_week_put_and_both_undos(build, monkeypatch):
    c = build(goal=False)
    seed(c)
    add(c)
    t = data(start(c))
    assert t == read(c)["try"] == data(start(c))
    assert (t["usual"], t["limit"], t["state"]) == (2, 1, "running")
    assert t["from"] == "2026-12-26" and t["to"] == "2027-01-01"
    assert [d["state"] for d in t["days"]] == ["clear"]+["ahead"]*6
    assert start(c, "another").status_code == 422
    path = TRIES+f'/{t["id"]}'
    assert data(c.patch(path, json={"limit": 0}))["limit"] == 0
    assert c.post(path+"/put", json={"request_id": "p"}).status_code == 422
    week(c)
    bought = data(c.post("/api/entries", json=dict(item="स्विगी", category="eating_out", amount=80, request_id="buy")))
    later(monkeypatch, 7)
    assert read(c)["try"]["state"] == "missed"
    data(undo(c, bought["batch_id"]))
    page = read(c)
    assert page["try"]["saved"] == 300.5 and page["try"]["state"] == "kept"
    assert page["done"] == dict(kept=1, ended=1, put=0, kept_amount=300.5)
    assert "Goa trip" in page["try"]["text"]
    put = data(c.post(path+"/put", json={"request_id": "p"}))
    assert put == data(c.post(path+"/put", json={"request_id": "p"}))
    assert c.post(path+"/put", json={"request_id": "second"}).status_code == 422
    assert read(c)["done"]["put"] == 300.5
    assert data(c.get("/api/goals"))["goals"][0]["saved"] == 300.5
    data(undo(c, put["batch_id"]))
    assert read(c)["done"]["put"] == 0
    assert c.post(path+"/put", json={"request_id": "p"}).status_code == 404
    later(monkeypatch, 120)
    assert read(c)["try"]["state"] == "kept"


@pytest.mark.parametrize("answer", ["kept", "missed"])
def test_sparse_week_asks_and_believes(build, monkeypatch, answer):
    c = build(goal=False)
    seed(c)
    t = data(start(c))
    path = TRIES+f'/{t["id"]}'
    later(monkeypatch, 6)
    assert read(c)["try"]["state"] == "running"
    later(monkeypatch, 7)
    assert read(c)["try"]["state"] == "unsure" and not read(c)["done"]["kept"]
    assert data(c.patch(path, json=dict(answer=answer)))["state"] == answer
    assert c.post(path+"/put", json={"request_id": "p"}).status_code == 422
    assert read(c)["done"]["kept"] == int(answer=="kept")


def test_private_stopped_and_bad_limits(build, make):
    c = build(goal=False)
    seed(c)
    for limit in (True, -1, 2, 1.5, "0", None):
        assert start(c, limit=limit).status_code == 422
    t = data(start(c, limit=0))
    path = TRIES+f'/{t["id"]}'
    other = make()
    join(other)
    assert other.delete(path).status_code == 404
    assert c.patch(path, json=dict(answer="kept")).status_code == 422
    assert data(c.delete(path))["state"] == "stopped"
    assert not read(c)["done"]["ended"]
    assert data(start(c, "again"))["id"] != t["id"]


def test_two_apps_one_try_and_one_move(tmp_path, monkeypatch):
    later(monkeypatch, 0)
    clients = [TestClient(create_app(Settings(), Store(str(tmp_path/"shared.db")), FakeSarvam()), base_url=BASE)
               for _ in range(2)]
    c, other = clients
    join(c)
    other.cookies.update(c.cookies)
    seed(c)
    add(c)
    with ThreadPoolExecutor(2) as pool:
        results = list(pool.map(lambda i: start(clients[i], str(i)), range(2)))
        assert sorted(r.status_code for r in results) == [200, 422]
        week(c)
        later(monkeypatch, 7)
        path = TRIES+f'/{read(c)["try"]["id"]}/put'
        moves = list(pool.map(lambda i: clients[i].post(path, json=dict(request_id=f"m{i}")), range(2)))
        assert sorted(r.status_code for r in moves) == [200, 422]
    assert read(other)["done"]["put"] == 300.5


def test_empty_week_without_a_single_entry_is_unsure(build, monkeypatch):
    c = build(goal=False)
    seed(c)
    store = c.app.state.store
    today = store.entries_between(1, NOW.date(), NOW.date())[0]
    data(c.delete(f"/api/entries/{today.id}?request_id=delete"))
    data(start(c))
    later(monkeypatch, 7)
    t = read(c)["try"]
    assert t["state"] == "unsure" and t["saved"] == 0
    assert all(d["state"] == "empty" for d in t["days"])


@pytest.mark.parametrize("kind", ["small", "day"])
def test_other_limits_and_cost_cap(build, monkeypatch, kind):
    c = build(goal=False)
    seed(c, 0)
    items = ["tea", "coffee", "cake", "chips"] if kind == "small" else ["Ola"]
    rows = [Action("add", None, name, 8000, "eating_out" if kind == "small" else "local_travel",
                   NOW.date()-timedelta((i*3+j+1) if kind == "small" else (j+1)*7))
            for i, name in enumerate(items) for j in range(3)]
    c.app.state.store.apply(1, rows, "others")
    assert read(c)["findings"][0]["kind"] == kind
    assert start(c, limit=0).status_code == 422
    t = data(start(c))
    assert t["limit"] == (2 if kind == "small" else 0)
    week(c)
    later(monkeypatch, 7)
    assert read(c)["try"]["saved"] == (240 if kind == "small" else 60)


def test_a_believed_answer_credits_only_what_the_limit_left_over(build, monkeypatch):
    c = build(goal=False)
    seed(c)
    add(c)
    path = TRIES+f'/{data(start(c))["id"]}'
    later(monkeypatch, 7)
    t = data(c.patch(path, json=dict(answer="kept")))
    assert t["saved"] == 150.25 and "150.25" in t["text"]
    data(c.post(path+"/put", json={"request_id": "p", "expected_saved": 150.25}))
    assert read(c)["done"]["put"] == read(c)["done"]["kept_amount"] == 150.25


def test_purchases_before_the_tap_do_not_count(build, monkeypatch):
    c = build(goal=False)
    seed(c, 0)
    rows = [Action("add", None, "Swiggy", 30000, "eating_out", NOW.date()-timedelta(i)) for i in (0, 7, 14, 21)]
    c.app.state.store.apply(1, rows, "weekly")
    t = data(start(c))
    assert (t["limit"], t["count"], t["days"][0]["state"]) == (0, 0, "clear") and " 0 " in t["title"]
    path = TRIES+f'/{t["id"]}'
    assert data(c.patch(path, json=dict(limit=0)))["count"] == 0
    bought = data(c.post("/api/entries", json=dict(item="Swiggy", category="eating_out", amount=80, request_id="now")))
    assert read(c)["try"]["count"] == 1 and read(c)["try"]["days"][0]["state"] == "bought"
    data(undo(c, bought["batch_id"]))
    week(c)
    later(monkeypatch, 7)
    assert read(c)["try"]["state"] == "kept" and read(c)["try"]["saved"] == 300


def test_plans_stored_before_still_count_everything():
    from app.habit_tries import by_date, evaluate
    from tests.test_habits import expense
    old = dict(finding="often-x", kind="often", key="swiggy", name="Swiggy", weekday=None, usual=2, limit=1,
               price=10000, cost=20000, start=expense(0).day, answer=None)
    assert evaluate(old, by_date([expense(0)]), expense(0).day)[:2] == ("running", 1)


def test_changes_count_towards_the_day_and_a_repeat_does_not(make, monkeypatch):
    from tests.calls import code, usage
    monkeypatch.setattr("app.guard.arrival", lambda: NOW)
    c = make(edits_per_day=5)
    join(c, "en-IN")
    seed(c)
    t = data(start(c))
    path = TRIES+f'/{t["id"]}'
    assert data(start(c)) == t
    data(c.patch(path, json=dict(limit=0)))
    data(c.patch(URL, json=dict(nudges=False)))
    data(c.patch(URL, json=dict(ask_goal=False)))
    assert usage(c, "edit") == 4
    data(c.delete(path))
    assert code(start(c, "again"), 429) == "limit"
    assert data(start(c))["state"] == "stopped"
    assert read(c)["try"]["state"] == "stopped" and usage(c, "edit") == 5


def test_a_deposit_counts_once(make, monkeypatch):
    from tests.calls import usage
    c = make(edits_per_day=4)
    later(monkeypatch, 0)
    join(c, "en-IN")
    seed(c)
    add(c)
    t = data(start(c))
    week(c)
    later(monkeypatch, 7)
    path = TRIES+f'/{t["id"]}/put'
    put = data(c.post(path, json={"request_id": "p"}))
    assert put == data(c.post(path, json={"request_id": "p"}))
    assert usage(c, "edit") == 3 and read(c)["done"]["put"] == 300.5


def test_no_deposit_beyond_the_daily_limit(make, monkeypatch):
    from tests.calls import code
    c = make(edits_per_day=1)
    later(monkeypatch, 0)
    join(c, "en-IN")
    seed(c)
    t = data(start(c))
    week(c)
    later(monkeypatch, 7)
    data(c.patch(URL, json=dict(nudges=True)))
    body = dict(name="Phone", icon="phone", target=20000, request_id="p")
    assert code(c.post(TRIES+f'/{t["id"]}/put', json=body), 429) == "limit"
    assert not data(c.get("/api/goals"))["goals"] and not read(c)["try"]["put"]
