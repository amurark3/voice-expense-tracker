import pytest

from app.rules import today_india
from tests.calls import code, join, usage
from tests.fakes import FakeSarvam


@pytest.fixture
def client(make):
    client = make(FakeSarvam(fail=True))
    join(client)
    return client


def add(client, request="a1", **fields):
    return client.post("/api/entries", json={"item": "chai", "amount": 40, "request_id": request, **fields})


def total(client):
    return client.get("/api/week").json()["data"]["total"]


def test_adds_while_sarvam_is_down(client):
    entry = {"id": 1, "item": "chai", "amount": 40.5, "category": "other", "date": today_india().isoformat()}
    reply = add(client, amount=40.5)
    assert reply.json() == {"success": True, "error": None, "data": {
        "batch_id": 1, "changes": [{"before": None, "after": entry}]}}
    assert usage(client, "sarvam") == 0


def test_repeats_and_undoes_like_other_changes(client):
    first = add(client).json()
    assert [add(client).json() for _ in range(4)] == [first] * 4
    assert total(client) == 40
    client.post(f"/api/batches/{first['data']['batch_id']}/undo")
    assert total(client) == 0
    assert code(add(client), 404) == "not_found"


def test_a_picked_category_is_remembered(client):
    def category(reply):
        return reply.json()["data"]["changes"][0]["after"]["category"]

    assert category(add(client, "a1", category="Office")) == "Office"
    assert category(add(client, "a2", item=" CHAI ")) == "Office"
    assert category(add(client, "a3", category="groceries")) == "groceries"
    assert category(add(client, "a4")) == "groceries"


@pytest.mark.parametrize("fields", [
    {"item": " "}, {"item": None}, {"amount": None}, {"amount": 0}, {"amount": "40"}, {"amount": 1_000_001},
    {"date": "2999-01-01"}, {"date": "x"}])
def test_bad_values_are_refused(client, fields):
    assert code(add(client, **fields), 422) == "invalid"
    assert total(client) == 0


def test_has_its_own_daily_limit(make):
    client = make(FakeSarvam(fail=True), by_hand_per_day=1, recordings_per_day=0, network_per_day=1)
    join(client)
    assert add(client, amount=0).status_code == 422
    assert add(client).status_code == 200
    assert add(client).status_code == 200
    assert code(add(client, "a2"), 429) == "limit"


def patch(client, request, **fields):
    return client.patch("/api/entries/1", json={"request_id": request, **fields})


def test_edits_are_limited_and_empty_ones_leave_no_trace(make):
    client = make(edits_per_day=2)
    join(client)
    add(client)
    for n in range(5):
        same = patch(client, f"s{n}", amount=40, item="chai", date=today_india().isoformat())
        assert same.json()["data"] == {"batch_id": None, "changes": []}
    assert patch(client, "m1", category="other").json()["data"]["batch_id"] == 2  # now it is the user's choice
    assert patch(client, "m1", category="other").json()["data"]["batch_id"] == 2
    assert client.delete("/api/entries/1?request_id=d1").json()["data"]["batch_id"] == 3
    add(client, "a2")
    assert code(client.delete("/api/entries/2?request_id=d2"), 429) == "limit"
    assert client.post("/api/batches/3/undo").status_code == 200


def test_needs_a_visitor(make):
    assert code(add(make()), 401) == "no_visitor"


def test_a_zero_character_cannot_reach_the_database(client):
    """Postgres refuses it in any text."""
    reply = add(client, item="chai\0patti", category="Goa\0trip").json()["data"]["changes"][0]["after"]
    assert (reply["item"], reply["category"]) == ("chai patti", "Goa trip")
    assert code(add(client, "a\0"), 422) == "invalid"
