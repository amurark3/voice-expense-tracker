import pytest

from app.rules import today_india
from tests.calls import code, join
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
    assert client.app.state.sarvam.asked == []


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


def test_needs_a_visitor(make):
    assert code(add(make()), 401) == "no_visitor"
