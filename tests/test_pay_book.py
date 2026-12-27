"""The book the phone reads, several payments at once, refunds and money that came in."""
import sqlite3
from hashlib import sha256

import pytest
from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app
from app.rules import today_india
from app.store import Store
from tests.calls import code, join
from tests.fakes import FakeSarvam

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


SHEET = ("Date,Details,Debit,Credit,Ref No,Balance\n{day},CHAAYOS,250,,,500\n{day},UPI/DR/611112223333/CHAAYOS,250,,,250\n"
         "{day},Chaayos,150,,,9\n")


def statement(client, sheet, **words):
    day = today_india().strftime("%d/%m/%Y")
    return client.post("/api/statements", content=sheet.format(day=day, **words).encode()).json()["data"]["rows"]


def test_a_statement_does_not_bring_back_what_a_refund_took_off(make):
    for amount, left in ((10000, "duplicate"), (25000, "")):
        client = make()
        join(client)
        entry = payment(client, item="Chaayos").json()["data"]["changes"][0]["after"]["id"]
        undo = take_off(client, entry, amount).json()["data"]["batch_id"]
        assert [r["reason"] for r in statement(client, SHEET)] == ["duplicate", "duplicate", left]
        assert book(client)["back"] == [dict(item="Chaayos", amount=25000, date=DAY)]
        client.post(f"/api/batches/{undo}/undo")
        assert not book(client)["back"]
        assert [r["reason"] for r in statement(client, SHEET)] == ["duplicate", "duplicate", ""]


def test_a_statement_knows_income_and_card_bills_from_messages(make):
    client = make()
    join(client)
    for ref, more in (("i", dict(flow="income", item="My salary", kind="salary", amount=4500000)),
                      ("c", dict(flow="payment", card="HDFC", in_book=True, amount=500000))):
        assert client.post("/api/money", json=dict(more, date=DAY, source=source(ref), request_id=ref)).is_success
    sheet = ("Date,Details,Debit,Credit,Balance\n{day},NEFT CR-ACME LTD-SALARY DEC,,45000,5\n"
             "{day},HDFC CREDIT CARD PAYMENT XX1234,5000,,5\n{day},HDFC CREDIT CARD PAYMENT XX1234,5001,,5\n")
    assert [r["reason"] for r in statement(client, sheet)] == ["duplicate", "duplicate", "card"]


def test_two_friends_who_send_the_same_are_two(make):
    client = make()
    join(client)
    assert several(client, row("a", "income", item="Ramesh", kind="gift"), request="1").json()["data"]["batch_id"]
    assert several(client, row("b", "income", item="Suresh", kind="gift"), row("c", item="Metro"), request="2").json()["data"]["batch_id"]
    assert several(client, row("d", item="Dosa Hut"), request="3").json()["data"]["batch_id"]
    assert several(client, row("e", item="Dosa Hut"), request="4").json()["data"] == {"duplicates": [0]}


@pytest.mark.parametrize("more", ["", ", item TEXT NOT NULL, amount INTEGER NOT NULL, day TEXT NOT NULL"])
def test_a_database_with_an_earlier_table_of_refunds_still_works(tmp_path, more):
    path = str(tmp_path / "old.db")
    with sqlite3.connect(path) as db:
        db.execute(f"CREATE TABLE pay_refunds (list_id INTEGER, source TEXT, batch INTEGER{more})")
    with TestClient(create_app(Settings(secure_cookie=False), Store(path), FakeSarvam())) as client:
        join(client)
        entry = payment(client, item="Chaayos").json()["data"]["changes"][0]["after"]["id"]
        assert take_off(client, entry, 10000).is_success
        assert book(client)["refunds"] == [source("refund")]
