"""What banks really print in the narration, with invented numbers."""
from datetime import date

import pytest

from app.statement_rows import prepare

TODAY = date(2026, 12, 26)


def read(text, **more):
    rows, _ = prepare([{"date": "24/12/26", "item": text, "debit": "250.00", **more}], TODAY)
    return rows[0]["item"], rows[0]["reason"]


@pytest.mark.parametrize("text,name", [
    ("UPI-SWIGGY-SWIGGY8@YBL-YESB0000001-412345678901-UPI", "Swiggy"),
    ("UPI/412345678901/Payment from Ph/swiggy@ybl/YES BANK", "Swiggy"),
    ("UPI/412345678901/UPI/blinkit.pay@icici/ICICI Bank", "Blinkit"),
    ("TO TRANSFER-UPI/DR/412345678901/ZOMATO/YESB/zomato@hdf/Payment", "Zomato"),
    ("BIL/ONL/000512/AIRTEL/8877", "Airtel"), ("ME DC SI 416021XXXXXX1234 NETFLIX", "Netflix"),
    ("ACH D- HDFC LTD-EMI 5521", "HDFC Ltd"), ("EMI 55213 CHQ S5521", "EMI"), ("UPI-IRCTC-irctc@sbi-X", "IRCTC"),
    ("POS 416021XXXXXX1234 DMART MUMBAI", "Dmart Mumbai"), ("UPI-RETURN GIFTS CO-gift@ybl-X", "Return Gifts Co"),
    ("LOAN PROCESSING FEE", "Loan Processing Fee"), ("UPI-MS DHONI STORE-ms@ybl-X", "Ms Dhoni Store")])
def test_a_name_someone_would_know(text, name):
    assert read(text) == (name, "")


@pytest.mark.parametrize("text", [
    "IB BILLPAY DR-HDFCCC-416021XXXXXX1234", "BIL/ONL/SBICARD/4160", "CC 0004160XXXXXXXX1234 AUTOPAY SI-TAD",
    "UPI-CRED-cred.club@axisb-X", "NEFT DR-AXIS CREDIT CARD-4160"])
def test_paying_a_card_is_not_spending_again(text):
    assert read(text)[1] == "card"


@pytest.mark.parametrize("text,more", [
    ("CHQ RETURN 0012", {}), ("UPI-SWIGGY-X", {"status": "PROCESSING"}), ("UPI-REVERSAL-412345-SWIGGY", {}),
    ("RETURNED NEFT-0012", {})])
def test_money_that_did_not_go(text, more):
    assert read(text, **more)[1] == "failed"


def test_a_phone_number_or_a_persons_id_never_becomes_a_name():
    assert read("UPI/412345678901/Payment from Ph/9876543210@ybl/YES BANK")[0] in ("", "Yes Bank")
    assert "ravi" not in read("UPI/412345678901/Payment from Ph/ravi.k1987@ybl/YES BANK")[0].casefold()
