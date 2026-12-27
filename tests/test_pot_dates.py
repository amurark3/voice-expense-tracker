"""An event has one date even when the money will be ready on a different day."""
from datetime import timedelta

import pytest

from app.rules import Action
from tests.test_goal_check import NOW, build, check  # noqa: F401
from tests.test_pots import URL, add, book, data, move, undo


def test_defaults_and_explicit_changes(build):
    c = build(goal=False)
    for icon in "trip gift festival school phone home vehicle clothes health emergency other".split():
        add(c, "X " + icon, icon=icon, request=icon)
    for goal in book(c)["goals"]:
        assert goal["fixed"] is (goal["icon"] in {"trip", "gift", "festival", "school"})
    number = add(c, "My birthday", request="party", fixed=False)
    path = f"{URL}/{number}"
    assert data(c.get(path))["fixed"] is False
    for invalid in (0, "true", None):
        assert c.patch(path, json=dict(fixed=invalid, request_id="no")).status_code == 422
    batch = data(c.patch(path, json=dict(fixed=True, request_id="yes")))["batch_id"]
    assert data(c.get(path))["fixed"] is True
    data(undo(c, batch))
    assert data(c.get(path))["fixed"] is False


@pytest.mark.parametrize("fixed", [True, False])
def test_projection_survives_take_and_undo(build, monkeypatch, fixed):
    c = build(goal=False)
    path = f"{URL}/{add(c, by='2027-01-05', saved=400, fixed=fixed)}"
    monkeypatch.setattr("app.guard.arrival", lambda: NOW + timedelta(days=2))
    ahead = data(c.get(path))
    assert ahead["ready_on"] == "2026-12-31" and ahead["short"] == 0
    if fixed:
        assert "5 days before" in ahead["text"]
    take = data(move(c, path, 300, kind="take"))
    late = data(c.get(path))
    assert late["by"] == "2027-01-05" and late["short"] == 500
    assert late["ready_on"] == "2027-01-15"
    if fixed:
        assert "500" in late["text"] and "5 January" in late["text"] and "15 January" not in late["text"]
    else:
        assert "15 January" in late["text"]
    data(undo(c, take["batch_id"]))
    assert data(c.get(path)) == ahead


def test_fixed_check_uses_the_whole_price_and_the_existing_gap(build, monkeypatch):
    c = build()
    add(c, by="2027-02-04", saved=100)
    assert data(check(c, 400))["goal"]["short"] == 400
    answer = data(check(c, 600, thing="shoes"))
    g = answer["goal"]
    assert g["fixed"] and g["from"] is g["to"] is g["days"] is None
    assert (g["more_a_month"], g["short"]) == (450, 600)
    assert "450" in answer["text"] and "Goa trip" in answer["text"] and "later" not in answer["text"]
    monkeypatch.setattr("app.guard.arrival", lambda: NOW + timedelta(days=10))
    assert book(c)["goals"][0]["short"] == 600
    assert data(check(c, 100))["goal"]["short"] == 700


def test_fixed_without_date_or_pace_and_due_today(build):
    c = build(goal=False)
    number = add(c)
    answer = data(check(c, 150))
    assert answer["goal"]["share"] == 15 and "15%" in answer["text"]
    data(c.patch(f"{URL}/{number}", json=dict(by="2026-12-26", request_id="due")))
    goal = book(c)["goals"][0]
    assert goal["short"] == 1000 and goal["ready_on"] is None
    assert data(check(c, 100))["goal"]["more_a_month"] is None


def test_fixed_tip_is_about_money(build):
    c = build(goal=False)
    add(c, monthly=300)
    c.app.state.store.apply(1, [Action("add", None, "coffee", 1500, "chai_snacks", NOW.date())] * 4, "tea")
    tip = book(c)["tip"]
    assert tip["adds"] == tip["saves"] == 30 and tip["sooner"] is None
    assert "10%" in tip["text"] and "sooner" not in tip["text"]


def test_fixed_at_pace_and_money_needed_for_a_short_deadline(build):
    c = build(goal=False)
    add(c, by="2027-01-05")
    answer = data(check(c, 80.01))
    assert "5 January" in answer["text"] and "80.01" in answer["text"]
    assert answer["goal"]["short"] == 80.01
    assert answer["goal"]["more_a_month"] == 240.03


def test_named_event_defaults_across_scripts(build):
    c = build(goal=False)
    for name in "शादी বিয়ে திருமணம் పెళ్లి लग्न લગ્ન ಮದುವೆ കല്യാണം ਵਿਆਹ ବାହାଘର Wedding".split():
        add(c, name, request=name)
    assert all(g["fixed"] for g in book(c)["goals"])


def test_a_lead_can_absorb_the_price_and_a_gap_needs_catching_up(build, monkeypatch):
    c = build(goal=False)
    add(c, by="2027-02-04", saved=200)
    monkeypatch.setattr("app.guard.arrival", lambda: NOW + timedelta(days=4))
    ahead = data(check(c, 100))
    assert ahead["goal"]["short"] == ahead["goal"]["more_a_month"] == 0
    assert "more a month" not in ahead["text"]
    monkeypatch.setattr("app.guard.arrival", lambda: NOW + timedelta(days=10))
    late = data(check(c, 100))
    assert late["goal"]["short"] == late["goal"]["more_a_month"] == 300
    assert "300" in late["text"]


def test_fixed_tip_still_helps_before_first_deposit(build, monkeypatch):
    c = build(goal=False)
    add(c, by="2027-02-04")
    monkeypatch.setattr("app.guard.arrival", lambda: NOW + timedelta(days=1))
    c.app.state.store.apply(1, [Action("add", None, "Swiggy", 5000, "eating_out", NOW.date())] * 4, "food")
    tip = book(c)["tip"]
    assert tip["adds"] == 100 and tip["sooner"] is None


def test_one_day_is_singular_for_both_kinds(build, monkeypatch):
    c = build(goal=False)
    number = add(c, by="2027-01-05", saved=225)
    monkeypatch.setattr("app.guard.arrival", lambda: NOW + timedelta(days=2))
    assert "1 day before" in book(c)["goals"][0]["text"]
    data(c.patch(f"{URL}/{number}", json=dict(fixed=False, request_id="flex")))
    assert "1 day." in data(check(c, 10))["text"]
