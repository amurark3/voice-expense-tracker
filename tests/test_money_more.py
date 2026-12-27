import pytest

from app.statement_pdf import extracted
from tests.calls import code
from tests.test_money import BANK, CARD, guest, manual, month, post, read, save, undo


def test_received_never_income_pdf_or_csv(guest):
    draft = read(guest, CARD)
    row, credit = draft["rows"]
    assert row["selected"] and not credit["selected"] and credit["flow"] == "skip"
    fields = dict(credit_card=True, card="HDFC XX1122", date="25/04/25", amount="100.19", due="01/05/25",
                  rows=[dict(date="02/04/25", item="Uber", debit="100.19")])
    assert extracted(fields, {}, False)[0]["bill"] == draft["bill"]
    assert post(guest, "bill", rows=[row], bill=draft["bill"])["batch_id"]
    assert not post(guest, "repeat", rows=[row], bill=draft["bill"])["batch_id"]
    assert not month(guest)["money"]["receipts"]


def test_reject_wrong_flow_and_roll_back(guest):
    salary, tea, part = read(guest, BANK)["rows"]
    for bad in [dict(salary, flow="expense"), dict(part, in_book=False, category="xxx"), part]:
        assert code(guest.post("/api/statements/save", json=dict(rows=[tea, bad], request_id="x")), 422)
    assert not month(guest)["money"]["months"]


def test_duplicate_payment_after_typing_and_choice(guest):
    p = dict(flow="payment", card="HDFC •1122", date="2025-04-28", amount=4010)
    assert manual(guest, "first", **p, in_book=True).is_success
    payment = read(guest, BANK)["rows"][-1]
    assert not payment["selected"] and payment["reason"] == "duplicate"
    assert post(guest, "again", rows=[payment]) == {"duplicates": [0]}
    for key, category in (("change", "health"), ("again", "fuel")):
        assert manual(guest, key, flow="choice", card=p["card"], in_book=False, category=category).is_success
        assert month(guest)["categories"] == [dict(category=category, amount=40.1)]


def test_undo_respects_later_card_changes(guest):
    first = save(guest, "bank", BANK)
    second = save(guest, "card", CARD)
    assert code(guest.post(f"/api/batches/{first['batch_id']}/undo"), 409)
    undo(guest, second)
    undo(guest, first)
    assert not month(guest)["money"]["months"]


@pytest.mark.parametrize("bad", [dict(date="2025-02-30"), dict(due="2025-01-01"), dict(card=" ")])
def test_bad_bill(guest, bad):
    fields = dict(flow="bill", amount=10000, date="2025-03-01", card="A")
    assert code(manual(guest, "x", **{**fields, **bad}), 422)
    assert not month(guest)["money"]["cards"]


@pytest.mark.parametrize("order", [("april", "card", "may"), ("card", "april", "may")])
def test_generated_files(guest, tmp_path, order):
    from tools.make_statement import main
    main(["--folder", str(tmp_path)])
    for name in order:
        save(guest, name, (tmp_path / (name + ".csv")).read_bytes())
    money = month(guest, "05")["money"]
    april, may, june = money["months"]
    assert april == dict(income=4200000, spent=825050, month="2025-04")
    assert may == dict(income=500025, spent=610000, month="2025-05")
    assert june == dict(income=0, spent=0, month="2025-06")
    assert money["report"] == dict(income=500025, spent=610000, stayed=-109975)
    assert money["cards"][0]["bills"][0]["left"] == 0


def test_new_payment_never_recreates_spending_deleted_by_hand(guest):
    fields = dict(flow="payment", card="Green", date="2025-04-01", amount=200)
    response = manual(guest, "a", **fields, in_book=False, category="health")
    entry = response.json()["data"]["changes"][0]["after"]["id"]
    assert guest.delete(f"/api/entries/{entry}?request_id=del").is_success
    assert manual(guest, "b", **dict(fields, date="2025-04-04")).is_success
    assert month(guest)["total"] == 2


def test_card_without_headings_and_total_after_rows(guest):
    bare = b"Date,Description,Amount\n01/04/25,Tea,-15\n02/04/25,Payment received,+5\n"
    response = guest.post("/api/statements?card=true", content=bare).json()["data"]
    assert response["bill"] and [r["flow"] for r in response["rows"]] == ["purchase", "skip"]
    rows = read(guest, bare + b"Total amount due,15\nDue date,04/05/25\n")
    assert rows["bill"]["amount"] == 1500 and len(rows["rows"]) == 2


def test_edited_card_category_is_not_lost(guest):
    response = save(guest, "a", BANK)
    entry = response["changes"][-1]["after"]["id"]
    assert guest.patch(f"/api/entries/{entry}", json=dict(category="trips", request_id="edit")).is_success
    assert manual(guest, "b", card="HDFC •1122", flow="payment", date="2025-04-30", amount=300).is_success
    assert dict(category="trips", amount=40.10) in month(guest)["categories"]


def test_stale_review_cannot_overwrite_preference(guest):
    part = dict(flow="payment", card="Mint", date="2025-04-03", amount=250)
    assert manual(guest, "p1", **part, in_book=False, category="health").is_success
    stale = dict(part, date="2025-04-04", in_book=False, category="fuel")
    assert code(manual(guest, "p2", **stale), 422)
    assert month(guest)["total"] == 2.5


def test_different_cards_of_same_issuer_and_choice_independence(guest):
    data = BANK + b"29/04/25,HDFC Credit Card Payment XX2233,35,\n"
    rows = read(guest, data)["rows"]
    assert rows[2]["card"] != rows[3]["card"]
    post(guest, "two", rows=[dict(rows[2], in_book=True), dict(rows[3], in_book=False, category="fuel")])
    assert month(guest)["total"] == 35
    assert [r["in_book"] for r in read(guest, data)["rows"][2:]] == [True, False]


def test_statement_completes_typed_bill_and_respects_due_date(guest):
    fields = dict(flow="bill", card="HDFC •1122", amount=10019, date="2025-04-25")
    assert manual(guest, "a", **fields).is_success
    assert code(manual(guest, "bad", **dict(fields, amount=5000)), 422)
    save(guest, "b", BANK)
    statement = save(guest, "s", CARD)
    [bill] = month(guest)["money"]["cards"][0]["bills"]
    assert bill["left"] == 6009 and bill["purchases"] and bill["overdue"]
    undo(guest, statement)
    [bill] = month(guest)["money"]["cards"][0]["bills"]
    assert bill["left"] == 6009 and not bill["purchases"] and not bill["due"] and not bill["overdue"]


def test_generic_collection_service_needs_a_card_name(guest):
    raw = b"Date,Details,Debit\n1/4/25,UPI-CRED-cred.club@axisb,500\n"
    [row] = read(guest, raw)["rows"]
    assert row["flow"] == "payment" and not row["card"]
    assert code(guest.post("/api/statements/save", json=dict(request_id="ambiguous",
                     rows=[dict(row, in_book=True)])), 422)


def test_different_card_products(guest):
    raw = (b"Date,Details,Debit\n1/4/25,HDFC Regalia Credit Card Payment,500\n"
           b"2/4/25,HDFC Millennia Credit Card Payment,500\n")
    left, right = read(guest, raw)["rows"]
    assert left["card"] != right["card"]
