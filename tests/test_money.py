from datetime import date

import pytest

from app.rules import Action
from tests.calls import join
from tests.test_statement_api import start

BANK = b"""Date,Details,Debit,Credit
01/04/25,Salary,,1000.09
02/04/25,Tea,10.01,
28/04/25,HDFC Credit Card Payment XX1122,40.10,
"""
MAY = b"Date,Details,Debit,Credit\n02/05/25,HDFC Credit Card Payment XX1122,60.09,\n"
CARD = b"""Credit Card Statement
Card Name,HDFC XX1122
Statement Date,25/04/2025
Total Amount Due,100.19
Payment Due Date,01/05/2025
Transaction Date,Description,Debit,Credit
02/04/25,Uber,100.19,
04/04/25,Payment Received,,20
"""


@pytest.fixture
def guest(make):
    client = make()
    join(client)
    return client


def read(client, data):
    result = start(client, data)
    assert result.is_success, result.text
    return result.json()["data"]


def post(client, request, **values):
    result = client.post("/api/statements/save", json=dict(request_id=request, **values))
    assert result.is_success, result.text
    return result.json()["data"]


def save(client, request, data):
    draft = read(client, data)
    rows = [r for r in draft["rows"] if r["selected"]]
    for r in rows:
        if r["flow"] == "payment" and r.get("in_book") is None:
            r.update(in_book=False, category="fuel")
    return post(client, request, rows=rows, bill=draft.get("bill"))


def month(client, number="04"):
    return client.get("/api/month?month=2025-" + number).json()["data"]


def undo(client, result):
    assert client.post(f"/api/batches/{result['batch_id']}/undo").is_success


def test_income_reasons_and_duplicates(guest):
    names = ["Salary", "Business receipts", "Savings interest", "Birthday gift", "Loan disbursement",
             "Self transfer", "Reversal", "Refund", "Unknown", "Freelance income"]
    csv = b"Date,Details,Credit\n" + b"".join(f"1/4/25,{s},2.05\n".encode() for s in names)
    rows = read(guest, csv)["rows"]
    assert [r["kind"] for r in rows if r["selected"]] == ["salary", "business", "interest", "gift", "business"]
    assert [r["reason"] for r in rows[4:9]] == ["loan", "self", "failed", "refund", "incoming"]
    assert all(r["flow"] == "income" for r in rows)
    chosen = [rows[0], rows[1]]
    before = guest.get("/api/week").json()
    result = post(guest, "one", rows=chosen)
    assert result["batch_id"] and not result["changes"]
    assert guest.get("/api/week").json() == before
    assert month(guest)["money"]["months"][0]["income"] == 410
    assert not post(guest, "two", rows=chosen)["batch_id"]
    assert read(guest, csv)["rows"][0]["reason"] == "saved"
    undo(guest, result)
    assert not month(guest)["money"]["months"]


@pytest.mark.parametrize("order", [(BANK, CARD, MAY), (CARD, BANK, MAY), (BANK, MAY, CARD)])
def test_both_orders_and_split_across_months(guest, order):
    for i, data in enumerate(order):
        result = save(guest, str(i), data)
        assert result["batch_id"]
        april = month(guest)
        if i == 0 and data == BANK:
            assert april["total"] == 50.11
        if i == 0 and data == CARD:
            assert april["money"]["cards"][0]["bills"][0]["overdue"]
    assert april["total"] == 110.20 and month(guest, "05")["total"] == 0
    assert april["money"]["months"][0]["stayed"] == 88989
    [card] = april["money"]["cards"]
    [bill] = card["bills"]
    assert bill["due"] == "2025-05-01" and not bill["left"] and not bill["overdue"]
    assert [p["amount"] for p in bill["payments"]] == [4010, 6009]
    undo(guest, result)
    if data == CARD:
        assert month(guest)["total"] == 50.11 and month(guest, "05")["total"] == 60.09
    else:
        assert month(guest)["money"]["cards"][0]["bills"][0]["left"] == 6009


def test_mixed_undo_and_private(guest, make):
    other = make()
    join(other)
    result = save(guest, "one", BANK)
    assert month(guest)["money"]["cards"][0]["unmatched"][0]["amount"] == 4010
    assert not month(other)["money"]["cards"] and not month(other)["money"]["months"]
    undo(guest, result)
    assert not month(guest)["money"]["months"] and not month(guest)["money"]["cards"]


def manual(client, request, **data):
    return client.post("/api/money", json=dict(request_id=request, **data))


def test_typed_income_retry_validation(guest):
    fields = dict(flow="income", item="<img>", amount=101, date="2025-03-01", kind="other")
    for invalid in [dict(item=" "), dict(amount=True), dict(amount=1.1), dict(amount=0),
                    dict(date="2025-02-30"), dict(date="2999-01-01"), dict(kind="wages")]:
        assert manual(guest, "bad", **{**fields, **invalid}).status_code == 422
    for _ in range(2):
        result = manual(guest, "ok", **fields).json()["data"]
    report = month(guest, "03")
    assert report["first"] <= "2025-03" and report["total"] == 0
    assert report["money"]["months"][0]["income"] == 101
    assert report["money"]["receipts"][0]["item"] == "<img>"
    undo(guest, result)
    assert not month(guest, "03")["money"]["months"]


def test_card_choices_partial_overpayment_and_change(guest):
    part = dict(flow="payment", card="Mint", date="2025-04-03", amount=250)
    assert manual(guest, "ask", **part).status_code == 422
    assert manual(guest, "ask", **part, in_book=False).status_code == 422
    assert manual(guest, "b", flow="bill", card="Mint", date="2025-04-01", amount=400).is_success
    assert manual(guest, "p1", **part, in_book=False, category="health").is_success
    assert manual(guest, "p2", **dict(part, date="2025-04-04")).is_success
    card = month(guest)["money"]["cards"][0]
    assert card["bills"][0]["extra"] == 100 and month(guest)["total"] == 5
    result = manual(guest, "pref", flow="choice", card="Mint", in_book=True).json()["data"]
    assert month(guest)["total"] == 0
    undo(guest, result)
    assert month(guest)["total"] == 5


def test_comparison_needs_coverage_and_income(guest, store):
    owner = store.visitor(guest.cookies["expenses"])[0]
    actions = [Action("add", None, "Tea", n, "fuel", date(2025, m, n)) for m in (3, 4) for n in (2, 9, 16, 24)]
    store.apply(owner, actions, "expenses")
    assert month(guest)["money"]["comparison"] == {"reason": "no_income"}
    for m in (3, 4):
        assert manual(guest, str(m), flow="income", item="A", kind="gift", amount=100*m,
                      date=f"2025-0{m}-01").is_success
    store.apply(owner, [Action("add", None, "Other", 300, "rent_society", date(2025, 3, 20))], "rent")
    assert month(guest)["money"]["comparison"] == dict(change=400, category="rent_society", delta=-300)
    assert month(guest, "03")["money"]["comparison"]["reason"] == "partial"
    store.apply(owner, [Action("add", None, "Tea", 1, "other", date(2023, n, 1)) for n in range(1, 13)], "old")
    assert len(month(guest)["money"]["months"]) == 12
