"""The book the phone reads, several payments at once, refunds and money that came in."""
from hashlib import sha256

from app.rules import today_india
from tests.calls import code, join

DAY = today_india().isoformat()


def source(text):
    return "pay:" + sha256(text.encode()).hexdigest()[:60]


def payment(client, ref="first", item="Lunch"):
    return client.post("/api/entries", json=dict(amount=250, date=DAY, item=item, request_id=source(ref)))


def book(client):
    return client.get("/api/pay/book").json()["data"]


def row(ref, flow="expense", **more):
    return {**dict(flow=flow, item="Chaayos", amount=25000, date=DAY, source=source(ref)), **more}


def several(client, *rows, request="many"):
    return client.post("/api/pay/several", json=dict(request_id=request, rows=list(rows)))


def entries(client):
    return client.get("/api/month?month=" + DAY[:7]).json()["data"]["entries"]


def take_off(client, entry, amount=25000, ref="refund", request="back"):
    return client.post("/api/pay/refund", json=dict(request_id=request, source=source(ref), entry=entry, amount=amount))


def test_the_book_is_only_for_its_owner_and_names_what_is_there(make):
    client, other = make(), make()
    assert code(client.get("/api/pay/book"), 401) == "no_visitor"
    join(client)
    join(other)
    first = payment(client, item="Chaayos").json()["data"]
    second = payment(client, "second").json()["data"]
    client.post(f"/api/batches/{second['batch_id']}/undo")
    client.post("/api/money", json=dict(request_id="m", flow="income", item="Acme", kind="salary", amount=4500000, date=DAY))
    found = book(client)
    assert found["saved"] == [found["entries"][0]["source"]] and len(found["gone"]) == 1
    assert found["entries"][0]["id"] == first["changes"][0]["after"]["id"]
    assert [i["kind"] for i in found["income"]] == ["salary"] and "chai_snacks" in found["shops"]
    assert not book(other)["entries"] and not book(other)["saved"]


def test_a_known_shop_gets_its_category_without_being_the_persons_choice(make):
    client = make()
    join(client)
    assert payment(client, item="CHAAYOS").json()["data"]["changes"][0]["after"]["category"] == "chai_snacks"
    assert not book(client)["learned"]


def test_several_at_once_with_one_undo(make):
    client = make()
    join(client)
    saved = several(client, row("a"), row("b", item="Metro", amount=4000),
                    row("c", "income", item="Acme", kind="salary", amount=4500000)).json()["data"]
    assert [c["after"]["category"] for c in saved["changes"]] == ["chai_snacks", "local_travel"]
    assert several(client, row("a")).json()["data"] == saved, "the same request again"
    again = several(client, row("a"), row("c", "income", item="Acme", kind="salary", amount=4500000), request="again")
    assert again.json()["data"]["batch_id"] is None
    near = several(client, row("d"), request="near").json()["data"]
    assert near == {"duplicates": [0]} and len(entries(client)) == 2
    assert several(client, row("d", confirmed=True), request="near2").json()["data"]["changes"]
    client.post(f"/api/batches/{saved['batch_id']}/undo")
    assert len(entries(client)) == 1 and not book(client)["income"]


def test_several_takes_only_payments_of_this_page(make):
    client = make()
    join(client)
    for bad in (row("a", source="a" * 64), row("a", "payment", card="HDFC"), row("a", "income"), row("a", date="2999-01-01")):
        assert several(client, bad).status_code == 422
    assert code(client.post("/api/statements/save", json=dict(request_id="s", rows=[row("a", category="other")])), 422)
    assert not entries(client)


def test_income_from_the_same_message_is_saved_once(make):
    client = make()
    join(client)
    json = dict(flow="income", item="Acme", kind="salary", amount=4500000, date=DAY, source=source("pay"))
    assert client.post("/api/money", json=dict(json, request_id="1")).json()["data"]["batch_id"]
    assert client.post("/api/money", json=dict(json, request_id="2", item="Renamed")).json()["data"]["batch_id"] is None
    assert len(book(client)["income"]) == 1


def test_a_refund_comes_off_once_and_can_be_undone(make):
    client, other = make(), make()
    join(client)
    join(other)
    entry = payment(client, item="Chaayos").json()["data"]["changes"][0]["after"]["id"]
    assert code(take_off(other, entry), 404) == "not_found"
    assert take_off(client, entry, 25001).status_code == 422
    part = take_off(client, entry, 10000).json()["data"]
    assert part["changes"][0]["after"]["amount"] == 150
    assert take_off(client, entry, 10000).json()["data"]["batch_id"] == part["batch_id"]
    assert take_off(client, entry, 10000, request="later").json()["data"] == {"batch_id": None, "changes": []}
    assert book(client)["refunds"] == [source("refund")]
    client.post(f"/api/batches/{part['batch_id']}/undo")
    assert entries(client)[0]["amount"] == 250 and not book(client)["refunds"]
    whole = take_off(client, entry, request="whole").json()["data"]
    assert whole["changes"][0]["after"] is None and not entries(client)
    client.post(f"/api/batches/{whole['batch_id']}/undo")
    assert entries(client)[0]["amount"] == 250
