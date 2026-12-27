"""Money must not be counted twice: what is in the book already, card bills, wallets and the person's own accounts."""
from datetime import date

import pytest

from app.statement_files import file_rows
from app.statement_rows import prepare
from tests.calls import join
from tests.test_statement_api import draft, save

HEAD = b"Date,Description,Debit,Credit,Balance\n"
BANK = HEAD + (b"02/04/2025,UPI/DR/412345678901/RAVI KUMAR/SBIN/x@y,120,,880\n03/04/2025,UPI-SWIGGY-x@y,340.50,,539.50\n"
               b"04/04/2025,NEFT-ACME LTD-SALARY,,42000,42539.50\n")


def reason(text, holder="Mrs. RANI DAS"):
    return prepare([dict(date="02/04/2025", item=text, debit="100", holder=holder)], date(2025, 5, 1))[0][0]["reason"]


def test_what_was_told_in_other_words_is_not_ticked_again(make):
    client = make()
    join(client)
    auto, dinner, salary = draft(client, BANK)
    typed = [dict(auto, item="Auto", source="a" * 64, date="2025-04-01"), dict(dinner, item="Dinner", source="b" * 64),
             dict(salary, item="My pay", source="income:" + "c" * 64)]
    assert save(client, typed).json()["data"]["batch_id"]
    rows = draft(client, BANK)
    assert [(r["reason"], r["selected"]) for r in rows] == [("duplicate", False)] * 3
    assert save(client, rows, "two").json()["data"]["duplicates"] == [0, 1, 2]
    assert len(save(client, [dict(r, confirmed=True) for r in rows], "three").json()["data"]["changes"]) == 2


def test_one_payment_in_the_book_explains_only_one_in_the_statement(make):
    client = make()
    join(client)
    lines = [f"02/04/2025,UPI-{name}-x@y,20,,{left}\n" for name, left in (("RAVI", 80), ("MOHAN", 60), ("SITA", 40))]
    data = HEAD + "".join(lines).encode()
    first, *_ = draft(client, data)
    save(client, [dict(first, item="Tea", source="a" * 64)])
    assert [r["reason"] for r in draft(client, data)] == ["duplicate", "", ""]
    # A payment that came from this very statement explains no other one.
    other = make()
    join(other)
    save(other, [draft(other, data)[0]])
    assert [r["reason"] for r in draft(other, data)] == ["saved", "", ""]


@pytest.mark.parametrize("text", [
    "BBPS/HDFC CREDIT CARD/412345", "SBI CARDS AND PAYMENT SERVICES", "UPI-ONECARD-onecard@ybl-X", "UPI-AMEX-americanexpress@ybl-X",
    "INFOBIL-ICICI CREDITCARD-X", "UPI-HDFC BANK CREDIT CARDS-x@hdfcbank-X", "NEFT-AXISCN-HDFC CARD 4160XXXX1234"])
def test_a_card_bill_by_any_name(text):
    assert reason(text) == "card"


@pytest.mark.parametrize("text", [
    "RUPAY CREDIT CARD PURCHASE DMART", "Paid to Swiggy UPI Transaction ID: 412345678901 Paid by HDFC Credit Card 1234",
    "HDFC DEBIT CARD POS DMART", "UPI-GIFT CARDS SHOP-x@y", "CREDIT CARD ANNUAL FEE"])
def test_buying_with_a_card_is_no_card_bill(text):
    assert reason(text) == ""


@pytest.mark.parametrize("text", [
    "UPI-PAYTM-ADD MONEY-paytm-add@paytm-X", "PAYTM WALLET LOAD 4123", "ADD MONEY TO PAYTM WALLET", "AMAZON PAY BALANCE LOAD", "UPI LITE TOP UP 41234",
    "UPI/LITE/412345678901/LOAD MONEY", "TRF TO SAVINGS A/C 50100123456789", "FD OPENING 123"])
def test_money_moved_to_a_wallet_or_an_own_account(text):
    assert reason(text) == "self"


@pytest.mark.parametrize("text", ["CWDR/412345/LAKE ROAD", "CASH WD 1234 MG ROAD", "CSH WDL 0012"])
def test_cash_by_any_name(text):
    [row] = prepare([dict(date="02/04/2025", item=text, debit="100")], date(2025, 5, 1))[0]
    assert (row["item"], row["reason"]) == ("ATM", "cash")


@pytest.mark.parametrize("holder,text", [
    ("ANITA SHARMA", "UPI/DR/412345678901/ANITA SH/SBIN/x@y/P"), ("RANI KUMARI DAS", "IMPS-41-RANI DAS-HDFC-X"),
    ("RANI DAS, S/O RAM", "IMPS-41-RANI DAS-HDFC-X"), ("RANI DAS", "IMPS-41-MRS RANI DAS-HDFC-X")])
def test_the_own_name_as_banks_shorten_it(holder, text):
    assert reason(text, holder) == "self"


def test_other_people_are_not_oneself():
    assert reason("UPI-RAVI DAS-x@y") == reason("UPI-RANI-x@y") == reason("UPI-RANI DASGUPTA-x@y") == ""


def test_a_name_with_a_title_above_the_table_is_the_holder():
    data = b"HDFC BANK Ltd.\nMRS RANI DAS\n12 LAKE ROAD\n" + HEAD + b"02/04/2025,IMPS-41-RANI DAS-ICIC-X,100,,900\n"
    assert prepare(file_rows(data), date(2025, 5, 1))[0][0]["reason"] == "self"
