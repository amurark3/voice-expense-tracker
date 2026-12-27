"""Named goals as seen from a guest book. Requests and dates are independent of the wall clock."""
from datetime import timedelta

import pytest

from app.i18n import LANGUAGES, placeholders, strings
from app.rules import Action
from tests.calls import code, join, usage
from tests.test_goal_check import NOW, build, check  # noqa: F401

URL = "/api/goals"
FIELDS = set("id name icon fixed short target saved left by monthly rate_day ready_on state needs_month put_this_month text".split())


def data(response):
    assert response.status_code == 200, response.text
    return response.json()["data"]


def book(client):
    return data(client.get(URL))


def add(client, name="Goa trip", target=1000, request="g", **more):
    body = dict(name=name, target=target, request_id=request, **more)
    return data(client.post(URL, json=body))["batch_id"]


def move(client, path, amount, request="p", kind="put"):
    return client.post(path + "/moves", json=dict(request_id=request, amount=amount, kind=kind))


def undo(client, batch):
    return client.post(f"/api/batches/{batch}/undo")


def test_contract_and_initial_money(build):
    c = build(goal=False)
    month = data(c.get("/api/goal"))
    assert book(c) == dict(goals=[], first=None, reached=[], tip=None, month=month)
    batch = add(c, saved=100.25, monthly=300)
    assert add(c, target=5) == batch
    page = book(c)
    goal, = page["goals"]
    assert set(goal) == FIELDS and page["first"] == goal["id"]
    assert (goal["state"], goal["icon"], goal["rate_day"], goal["left"]) == ("no_date", "trip", 10, 899.75)
    assert goal["ready_on"] == "2027-03-26" and goal["text"]
    week = data(c.get("/api/week"))
    assert week["goals"] == page and week["entries"] == [] and week["total"] == 0
    detail = data(c.get(f"{URL}/{goal['id']}"))
    m, = detail.pop("moves")
    assert detail == goal and m == dict(id=m["id"], amount=100.25, day="2026-12-26", batch_id=batch)
    assert usage(c, "sarvam") == 0
    data(undo(c, batch))
    assert not book(c)["goals"]


def test_moves_dates_conflicts_and_undo(build):
    c = build()
    add(c, by="2027-01-05")
    goal, = book(c)["goals"]
    assert (goal["rate_day"], goal["needs_month"], goal["state"]) == (100, 600, "new")
    path = f"{URL}/{goal['id']}"
    put = data(move(c, path, 200))["batch_id"]
    assert data(move(c, path, 200))["batch_id"] == put
    assert move(c, path, 201, "too", "take").status_code == 422
    take = data(move(c, path, 80.01, "t", "take"))["batch_id"]
    found = data(c.get(path))
    assert found["saved"] == 119.99 and found["by"] == "2027-01-05"
    assert [m["amount"] for m in found["moves"]] == [-80.01, 200]
    assert code(undo(c, put), 409) == "undo_conflict"
    data(undo(c, take))
    assert data(c.get(path))["by"] == goal["by"]
    data(undo(c, put))
    assert data(c.get(path))["moves"] == []


def test_first_edit_reached_remove_restore(build):
    c = build()
    add(c, saved=100)
    first = book(c)["first"]
    add(c, "phone", request="h", by="2027-02-01")
    second = book(c)["first"]
    assert first != second
    path = f"{URL}/{first}"
    pin = data(c.post(path + "/first", json={"request_id": "f"}))["batch_id"]
    assert book(c)["first"] == first
    patch = dict(name="Maa", target=99, by=None, monthly=None, icon="gift", request_id="e")
    changed = data(c.patch(path, json=patch))["batch_id"]
    assert code(undo(c, pin), 409) == "undo_conflict"
    done, = book(c)["reached"]
    assert (done["name"], done["state"], done["icon"], done["left"]) == ("Maa", "reached", "gift", -1)
    assert book(c)["first"] == second
    gone = data(c.delete(path, params={"request_id": "d"}))["batch_id"]
    assert not book(c)["reached"] and c.get(path).status_code == 404
    for batch in (gone, changed, pin):
        data(undo(c, batch))
    assert data(c.get(path))["saved"] == 100 and book(c)["first"] == second


def test_private_and_limited(build, make):
    c = build()
    for i in range(12):
        add(c, f"Pot {i}", request=str(i))
    assert c.post(URL, json=dict(name="extra", target=10, request_id="more")).status_code == 422
    other = make()
    assert other.get(URL).status_code == 401
    join(other)
    path = f"{URL}/{book(c)['first']}"
    assert other.get(path).status_code == move(other, path, 100).status_code == 404
    assert book(other)["goals"] == []


@pytest.mark.parametrize("bad", [dict(name=" "), dict(target=True), dict(saved=-1), dict(by="2026-12-25"),
                                 dict(by="March"), dict(target="12"), dict(icon="html"), dict(monthly=0)])
def test_invalid(build, bad):
    c = build()
    assert c.post(URL, json={**dict(name="Goa", target=100, request_id="a"), **bad}).status_code == 422
    assert book(c)["goals"] == []


def test_limit_counts_only_excess_and_checks_room_today(build):
    c = build()
    add(c, target=10000, monthly=3000, fixed=False)
    path = f"{URL}/{book(c)['first']}"
    data(move(c, path, 3000))
    assert book(c)["month"]["goal"]["until_end"] == 3000
    data(move(c, path, 600, "more"))
    now = book(c)["month"]["goal"]
    assert (now["until_end"], now["today"]["left"], now["spent"]) == (2400, 400, 0)
    assert data(check(c, 400))["goal"]["days"] == 0
    answer = data(check(c, 500.01, thing="headphones"))
    assert answer["goal"] == {"id": book(c)["first"], "name": "Goa trip", "days": 2,
                              "from": "2027-02-28", "to": "2027-03-02", "share": None,
                              "fixed": False, "by": None, "more_a_month": None, "short": 0}
    assert "Goa trip" in answer["text"] and "2 days" in answer["text"]
    assert data(c.get(path))["saved"] == 3600


def test_unknown_rate_and_history(build, monkeypatch):
    c = build(goal=False)
    assert data(check(c, 100))["goal"] is None
    add(c, saved=140)
    goal, = book(c)["goals"]
    assert goal["rate_day"] is goal["ready_on"] is None
    effect = data(check(c, 100))["goal"]
    assert effect["days"] is None and effect["share"] == 10
    monkeypatch.setattr("app.guard.arrival", lambda: NOW + timedelta(14))
    goal, = book(c)["goals"]
    assert (goal["rate_day"], goal["put_this_month"]) == (10, 0)


def test_even_path_and_late_projection(build, monkeypatch):
    c = build()
    add(c, by="2027-01-05", saved=200)
    monkeypatch.setattr("app.guard.arrival", lambda: NOW + timedelta(2))
    assert book(c)["goals"][0]["state"] == "on_track"
    monkeypatch.setattr("app.guard.arrival", lambda: NOW + timedelta(4))
    goal, = book(c)["goals"]
    assert (goal["state"], goal["ready_on"]) == ("late", "2027-01-15")


def test_tip_only_for_a_recurring_treat(build):
    c = build()
    add(c, monthly=300, fixed=False)
    def seed(item, category, price, count=4, ago=0):
        actions = [Action("add", None, item, price, category, NOW.date() - timedelta(ago + n)) for n in range(count)]
        c.app.state.store.apply(1, actions, item + str(ago))
    seed("beer", "eating_out", 20000)
    seed("chai", "health", 10000)
    seed("samosa", "chai_snacks", 900)
    seed("coffee", "chai_snacks", 1200, 3)
    seed("coffee", "chai_snacks", 1200, 1, 30)
    assert book(c)["tip"] is None
    seed("coffee", "chai_snacks", 1200, 1, 29)
    tip = book(c)["tip"]
    assert tip == dict(item="coffee", fewer=2, saves=24, adds=24, sooner=2, text=tip["text"])
    assert "Goa trip" in tip["text"]


@pytest.mark.parametrize("language", LANGUAGES)
def test_spoken_words(language):
    for key, text in strings("en-IN").items():
        if key.startswith("pots_"):
            assert sorted(placeholders(text)) == sorted(placeholders(strings(language)[key]))


def test_undoing_a_deleted_priority_cannot_replace_a_new_one(build):
    c = build()
    add(c)
    path = f"{URL}/{book(c)['first']}"
    data(c.post(path + "/first", json={"request_id": "a"}))
    add(c, "Bike", request="b")
    gone = data(c.delete(path, params={"request_id": "d"}))["batch_id"]
    second = book(c)["first"]
    pin = data(c.post(f"{URL}/{second}/first", json={"request_id": "f"}))["batch_id"]
    assert code(undo(c, gone), 409) == "undo_conflict"
    data(undo(c, pin))
    data(undo(c, gone))
    other = data(c.post(f"{URL}/{second}/first", json={"request_id": "x"}))["batch_id"]
    assert book(c)["first"] == second
    data(undo(c, other))
    assert book(c)["first"] != second


def test_only_deposits_after_a_limit_was_set_take_from_it(build, monkeypatch):
    c = build(goal=False)
    add(c, target=50000, saved=5000)
    monkeypatch.setattr("app.guard.arrival", lambda: NOW + timedelta(days=1))
    data(c.put("/api/goal", json=dict(saving=1000, money=10000, request_id="limit")))
    assert book(c)["month"]["goal"]["until_end"] == 9000
    number = book(c)["first"]
    for request, amount in (("same-day", 800), ("more", 700)):
        data(c.post(f"{URL}/{number}/moves", json=dict(amount=amount, kind="put", request_id=request)))
    # 1,000 were to stay anyway. Only what is put in beyond that leaves less to spend.
    assert book(c)["month"]["goal"]["until_end"] == 8500


def test_monthly_undo_keeps_the_original_storage_shape(build):
    import json
    c = build()
    with c.app.state.store._db() as db:
        row = db.execute("SELECT changes FROM batches WHERE list_id=1 AND request_id='goal'").fetchone()
    goal = json.loads(row[0])[0]["goal"]["after"]
    assert set(goal) == {"first", "last", "money", "saving", "after_entry", "batch"}
