"""The savings goal through the API: the form, the page, and what the slip says after an expense."""
from datetime import timedelta

import pytest

from app import goal_page
from app.rules import today_india
from tests.calls import code, join, usage, write
from tests.fakes import CHAI, FakeSarvam, done, wish


@pytest.fixture
def client(make):
    client = make(FakeSarvam(replies=[done(CHAI)]))
    join(client, "en-IN")
    return client


def put(client, saving=2000, money=100_000, request="g", **more):
    return client.put("/api/goal", json={"saving": saving, "money": money, "request_id": request, **more})


def see(client):
    return client.get("/api/goal").json()["data"]


def spend(client, amount, request="s", day=None):
    sent = {"item": "petrol", "amount": amount, "category": "fuel", "request_id": request, "date": day}
    return client.post("/api/entries", json=sent).json()["data"]


def test_without_a_goal(client):
    data = see(client)
    assert data["goal"] is data["again"] is None and "piggy bank" in data["text"]
    assert data["until"] == goal_page.month_end(today_india()).isoformat()


def test_a_goal_from_the_form(client):
    reply = put(client).json()["data"]
    assert reply["batch_id"] and reply["changes"] == []
    goal = see(client)["goal"]
    assert (goal["saving"], goal["money"], goal["first"], goal["over"]) == (2000, 100_000, today_india().isoformat(), False)
    assert goal["today"]["left"] == goal["today"]["share"] > 0 and goal["holds"] == 0
    assert goal["days"] == [{"date": goal["first"], "spent": 0, "share": goal["today"]["share"], "kept": True}]
    assert put(client, 5).json()["data"]["batch_id"] == reply["batch_id"] and see(client)["goal"]["saving"] == 2000
    assert client.post(f"/api/batches/{reply['batch_id']}/undo").status_code == 200 and see(client)["goal"] is None


def test_the_form_costs_nothing_from_sarvam(make):
    client = make(FakeSarvam(fail=True))
    join(client)
    assert put(client).status_code == 200 and usage(client, "sarvam") == 0


def note(text, **amounts):
    return {"text": f"goal_slip_{text}", "amounts": amounts}


def test_the_slip_says_what_is_left_for_today(client):
    assert "goal_note" not in spend(client, 10, "before")
    put(client)
    left = see(client)["goal"]["today"]["share"]
    assert spend(client, 100)["goal_note"] == note("left", amount=left - 100) == see(client)["note"]
    said = write(client).json()["data"]
    assert said["goal_note"] == note("left", amount=left - 140) and said["answer"] is None
    entry = said["changes"][0]["after"]["id"]
    changed = client.patch(f"/api/entries/{entry}", json={"amount": 50, "request_id": "e"}).json()["data"]
    assert changed["goal_note"] == note("left", amount=left - 150)
    gone = client.delete(f"/api/entries/{entry}", params={"request_id": "d"}).json()["data"]
    assert gone["goal_note"] == note("left", amount=left - 100)


def test_the_week_carries_the_goal_or_the_invitation(client, make):
    def week():
        return client.get("/api/week").json()["data"]["savings"]

    assert (week()["invite"], week()["goal"], week()["note"]) == (True, None, None)
    put(client)
    spend(client, 100)
    assert week() == see(client) and not week()["invite"] and week()["goal"]["spent"] == 100
    assert make().get("/api/week").json()["data"]["savings"] is None


def test_over_and_used_up(client):
    put(client)
    first = today_india()
    if first == goal_page.month_end(first):
        pytest.skip("the last day has no tomorrow")
    share = see(client)["goal"]["today"]["share"]
    over = spend(client, share + 80)["goal_note"]
    assert over["text"] == "goal_slip_over" and over["amounts"]["amount"] == 80 and over["amounts"]["daily"] >= 0
    assert spend(client, 98_100 - share, "s2")["goal_note"] == note("used_up", amount=1820)
    assert spend(client, 5000, "s3")["goal_note"] == note("all_gone")


def test_changing_only_the_saving_with_the_money_as_the_form_shows_it(client):
    put(client)
    spend(client, 100)
    assert put(client, 3000, request="h").status_code == 200
    goal = see(client)["goal"]
    assert (goal["saving"], goal["spent"]) == (3000, 100)
    assert put(client, 4000, None, "i").status_code == 200 and see(client)["goal"]["spent"] == 100
    assert put(client, 4000, 90_000, "j").status_code == 200
    assert (see(client)["goal"]["spent"], see(client)["goal"]["money"]) == (0, 90_000)


def test_saving_the_form_unchanged_does_nothing(client):
    put(client)
    assert put(client, request="h").json()["data"] == {"batch_id": None, "changes": []}


@pytest.mark.parametrize("sent,error", [
    (dict(saving=2000, money=2000), "goal_too_big"), (dict(saving=3000, money=2000), "goal_too_big"),
    (dict(saving=0), "invalid"), (dict(saving=-5), "invalid"), (dict(saving="2000"), "invalid"),
    (dict(saving=5, money=10 ** 9), "invalid"), (dict(saving=5, money=None), "invalid"), (dict(request=""), "invalid")])
def test_numbers_that_make_no_goal(client, sent, error):
    assert code(put(client, **sent), 422) == error and see(client)["goal"] is None


def test_removing_and_undoing(client):
    put(client)
    batch = client.delete("/api/goal", params={"request_id": "x"}).json()["data"]["batch_id"]
    assert see(client)["goal"] is None
    assert client.delete("/api/goal", params={"request_id": "y"}).json()["data"]["batch_id"] is None
    client.post(f"/api/batches/{batch}/undo")
    assert see(client)["goal"]["saving"] == 2000


def test_undo_after_a_later_change_is_refused(client):
    batch = put(client).json()["data"]["batch_id"]
    put(client, 3000, request="h")
    assert code(client.post(f"/api/batches/{batch}/undo"), 409) == "undo_conflict"


def test_after_the_end_the_same_numbers_are_offered(client):
    put(client)
    store, today = client.app.state.store, today_india()
    later = goal_page.month_end(today) + timedelta(1)
    data = goal_page.goal_view(store.goal(1), "en-IN", later)
    assert data["goal"]["over"] and data["goal"]["holds"] == 2000 and data["goal"]["today"] is None
    assert data["again"] == {"saving": 2000, "money": 100_000} and "again this month" in data["text"]
    change = goal_page.planned_change(store.goal(1), 2000, 100_000, later)
    assert (change.saving, change.money) == (200_000, 10_000_000)


def test_nobody_sees_the_goal_of_another(client, make):
    put(client)
    other = make()
    assert code(other.get("/api/goal"), 401) == "no_visitor"
    join(other)
    assert see(other)["goal"] is None


def test_a_goal_by_voice_has_an_undo_and_sound(make):
    sarvam = FakeSarvam(replies=[wish("set", saving=2000, money=90000), {"planned": 1}])
    client = make(sarvam)
    join(client, "en-IN")
    reply = write(client, "I have 90000 and want to save 2000").json()["data"]
    assert (reply["kind"], reply["changes"], "goal_note" in reply) == ("saved", [], False) and reply["batch_id"]
    assert client.post("/api/speech").content == b"mp3" and sarvam.spoken == [(reply["answer"], "en-IN")]
