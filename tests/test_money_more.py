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
    may, april = money["months"]
    assert april == dict(income=4200000, spent=825050, stayed=3374950, month="2025-04")
    assert may == dict(income=500025, spent=610000, stayed=-109975, month="2025-05")
    assert money["comparison"]["change"] == -3484925
    assert money["cards"][0]["bills"][0]["left"] == 0
