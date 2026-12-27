"""What banks really print in the narration, with invented numbers."""
import re
from datetime import date

import pytest

from app.statement_names import merchant
from app.statement_review import _category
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


@pytest.mark.parametrize("text,name", [
    # SBI
    ("TO TRANSFER-UPI/DR/412345678901/SWIGGY L/YESB/swiggystor/Pay--", "Swiggy"),
    ("WDL TFR   UPI/DR/412345678901/RAVI KUM/SBIN/ravi98765@/Payment 0097735162095 AT 01234 LAKE ROAD", "Ravi Kum"),
    ("by debit card-OTHPG 412345678901 IRCTC NEW DELHI--", "IRCTC"), ("DEBIT-ACHDr HDFC0000123 BAJAJ FINANCE--", "Bajaj Finance"),
    ("CREDIT INTEREST--", "Interest"), ("DEBIT-ATMCard AMC  607431*1234 --", "Debit Card Fee"),
    # HDFC
    ("IMPS-412345678901-RAVI KUMAR-HDFC-XXXXXXX1234-RENT", "Ravi Kumar"), ("50100123456789-TPT-RENT-RAVI KUMAR", "Ravi Kumar"),
    ("UPI-ZOMATO LTD-ZOMATO-ORDER@PTYBL-YESB0PTMUPI-412345678901-ZOMATO PAYMENT", "Zomato"),
    ("UPI-BUNDL TECHNOLOGIES-UPISWIGGY@ICICI-ICIC0DC0099-412345678901-UPI", "Swiggy"),
    ("INTEREST PAID TILL 31-MAR-2025", "Interest"), ("SMS CHARGES JAN-MAR25", "SMS Charges"),
    # ICICI
    ("UPI/SWIGGY/swiggy@ybl/Payment fr/YES BANK/412345678901/ICId1c2", "Swiggy"),
    ("UPI/412345678901/dinner/swiggy.stores@axb/Axis Bank Ltd", "Swiggy"),
    ("MMT/IMPS/412345678901/rent/RAVI KUMA/HDFC0000001", "Ravi Kuma"), ("VSI/NETFLIX/202504051220/509412345678/", "Netflix"),
    ("012301000123:Int.Pd:01-01-2025 to 31-03-2025", "Interest"), ("ACH/BAJAJ FINANCE LTD/ICIC7000/P1234", "Bajaj Finance Ltd"),
    # Axis, Kotak, Yes, Canara, Union, Baroda
    ("UPI/P2M/412345678901/BLINKIT/collect/YES BANK", "Blinkit"), ("UPI/P2A/412345678901/RAVI KUMAR/HDFC BANK/rent", "Ravi Kumar"),
    ("ECOM PUR/AMAZON PAY INDIA PVT/GURGAON/050425", "Amazon Pay"), ("Consolidated Charges for A/c", "Bank Charges"),
    ("UPI/Uber India Syst/412345678901/Payment from PhonePe", "Uber"), ("UPI/412345678901/From:rani@ok/To:zepto@ybl/Pay", "Zepto"),
    ("UPI/DR/412345678901/SWIGGY/YESB/**iggy@ybl/Payment//YBL1234/02/04/2025 12:22:31", "Swiggy"),
    ("UPI-MANDATE/412345678901/NETFLIX COM/netflixupi@icici/MandateExecute", "Netflix"),
    ("NACH-10-DR-TATA AIG INSURANCE-1234567", "Tata Aig Insurance"), ("POS PURCHASE MB STORES", "Mb Stores"),
    # Apps
    ("Paid to Swiggy UPI Transaction ID: 412345678901 Paid by HDFC Bank 1234", "Swiggy"), ("Money sent to Ravi Kumar", "Ravi Kumar")])
def test_names_of_each_bank(text, name):
    assert merchant(text) == name


def test_the_name_from_the_brief():
    assert read("UPI/DR/412345678901/SWIGGY/YESB/swiggy@ybl/Pay") == ("Swiggy", "")


@pytest.mark.parametrize("text", ["UPI/412345678901/Payment from Ph/9876543210@ybl/YES BANK", "UPI/DR/412345678901/9876543210/HDFC/98765@ybl/Pay",
                                  "TRF 98765 43210", "UPI-XXXXXX3210-X@Y-HDFC0000001-1", "4160 2112 3456 1234 / 50100-123-456"])
def test_no_number_and_no_bank_becomes_a_name(text):
    assert not re.search(r"\d|bank", merchant(text), re.I)


@pytest.mark.parametrize("text,reason", [
    ("TRF TO FD 123456", "self"), ("AUTO SWEEP TRANSFER", "self"), ("RD INSTALLMENT 0012", "self"), ("FD BOOKED 0012", "self"),
    ("UPI-CRED-cred.club@axisb-X", "card"), ("UPI/P2M/412345678901/CRED/bill/AXIS BANK", "card"),
    ("NWD-416021XXXXXX1234-S1ANMU12-MUMBAI", "cash"), ("NFS/CASH WDL/412345678903/LAKE ROAD/01-04-25", "cash"),
    ("ATM CARD AMC 2025", ""), ("DEBIT CARD PAYMENT DMART", ""), ("UPI-SELF CARE PHARMACY-x@y", ""), ("CREDITED TO CREDO STORE", "")])
def test_why_a_payment_is_left_out(text, reason):
    assert read(text)[1] == reason


def test_a_payment_to_ones_own_name_is_a_transfer_but_only_the_full_name():
    def reasons(holder, text):
        return prepare([{"date": "24/12/26", "item": text, "debit": "250", "holder": holder}], TODAY)[0][0]["reason"]
    assert reasons("Mrs. RANI DAS", "IMPS-412345678901-RANI DAS-HDFC-XXX1234") == "self"
    assert reasons("Mrs. RANI DAS", "UPI-RANI STORES-x@y") == reasons("RANI", "UPI-RANI-x@y") == ""


@pytest.mark.parametrize("name,category", [
    ("Swiggy", "eating_out"), ("Swiggy Instamart", "groceries"), ("Netflix", "entertainment"), ("Amazon", "clothes_shopping"),
    ("Starbucks", "chai_snacks"), ("Metro Shoes", "clothes_shopping"), ("Bescom", "bijli_gas_water"), ("Bajaj Finance", "emi_loans"),
    ("Country Delight", "milk_dairy"), ("Ravi Kumar", None), ("Vikas", None)])
def test_categories_without_a_model(name, category):
    assert _category(name.casefold(), {}) == category


@pytest.mark.parametrize("text,name", [
    ("UPI-RAVI KUMAR-ola.ravi@ybl-SBIN0000001-412345678901-UPI", "Ravi Kumar"), ("UPI-RAVI KUMAR-jio9876543210@ybl-X", "Ravi Kumar"),
    ("UPI/412345678901/Payment from Ph/ola.kumar@ybl/YES BANK", ""), ("UPI/412345678901/Payment from Ph/ola.money@ybl/YES BANK", "Ola"),
    ("UPI-ANI TECHNOLOGIES-olacabs@ybl-X", "Ola"), ("A/C XXXXXX1234 RAVI KUMAR", "Ravi Kumar"), ("CHQ PAID-MICR CTS-RAVI KUMAR", "Ravi Kumar")])
def test_a_person_with_an_address_like_a_shop(text, name):
    assert merchant(text) == name


@pytest.mark.parametrize("name,category", [
    ("Ola Kumari", None), ("Zee Khan", None), ("Vi Nguyen", None), ("Jio Thomas", None), ("Ola", "local_travel"), ("Ola Cabs", "local_travel"),
    ("Jio Recharge", "recharge_internet"), ("Vi Postpaid", "recharge_internet"), ("Zee", "entertainment")])
def test_a_person_called_like_a_shop_is_no_taxi(name, category):
    assert _category(name.casefold(), {}) == category
