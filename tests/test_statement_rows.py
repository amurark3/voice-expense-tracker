from datetime import date

import pytest

from app.statement_rows import csv_rows, prepare, merchant, Problem

TODAY = date(2026, 6, 9)


def read(text):
    return prepare(csv_rows(text.encode()), TODAY)


@pytest.mark.parametrize("head,row", [
    ("Date,Narration,Value Dt,Withdrawal Amt.,Deposit Amt.,Closing Balance",
     '03/04/25,UPI-SWIGGY-xxxx@ybl-1234,,120.05,,"1,29,497.00"'),
    ("Transaction Date,Transaction Remarks,Withdrawal Amount (INR),Deposit Amount (INR),Balance (INR)",
     "03-04-2025,UPI/DR/123456/SWIGGY/ICIC,120.05,,1000"),
    ("Txn Date\tDescription\tDebit\tCredit\tBalance", "3 Apr 2025\tTO TRANSFER-UPI/DR/456/SWIGGY\t120.05\t\t600"),
    ("Tran Date,Particulars,Debit,Credit,Balance", "03-APR-25,SWIGGY,120.05,0,1000"),
    ("Date,Description,Amount (Rs.),Dr / Cr,Balance", "3/4/2025,Swiggy,120.05,Dr,20"),
    ("Date & Time;Paid To;Amount;Status", "03/04/25 12:22;Swiggy;₹120.05;SUCCESS"),
    ("Transaction Date,Details,Amount,Type", "2025-04-03,Swiggy,120.05,Sent"),
    ("Date,Merchant,Amount", "03.04.2025,Swiggy,-120.05"),
])
def test_exports(head, row):
    rows, warning = read(f"\ufeffSample bank\n{head}\n{row}\n{head}\n")
    assert not warning
    [one] = rows
    assert (one["date"], one["item"], one["amount"], one["reason"]) == ("2025-04-03", "Swiggy", 12005, "")


def test_check_both_orders_missing_and_contradictory_signs():
    head = "Date,Details,Amount,Balance\n"
    lines = ["2/3/25,Tea,-10,100", "3/3/25,Milk,20,80", "4/3/25,Pay,+30,110"]
    for ordered in (lines, lines[::-1]):
        rows, warning = read(head + "\n".join(ordered))
        assert not warning
        assert rows[1]["reason"] == ""
        assert next(r for r in rows if r["item"] == "Pay")["reason"] == "incoming"
    for broken in ["-30,110", "-30,102"]:
        rows, warning = read(head + "\n".join(lines).replace("+30,110", broken))
        assert warning and rows[-1]["check"]


def test_reasons_and_redaction():
    data = ["SELF TRANSFER", "HDFC CREDIT CARD PAYMENT", "Refund", "ATM WDL",
            "UPI REVERSAL", "Payment failed", "Cashback", "Pending", "SBI NEFT OWN ACCOUNT"]
    rows, _ = read("Date,Description,Amount\n" + "".join(f"03/02/25,{s},100 Dr\n" for s in data))
    assert [r["reason"] for r in rows] == ["self", "card", "refund", "cash", "failed", "failed",
                                             "refund", "failed", "self"]
    assert merchant("UPI/DR/123456/RANI TEA/ICIC/raj@ybl/9000000000") == "Rani Tea"
    assert merchant("UPI-9876543210@okbank-XXXX1234-UTR123456") == ""
    assert merchant("Paid to चाय घर") == "चाय घर"


@pytest.mark.parametrize("value", ["1.005", "NaN", "0", "1e4", "10,00", "1000001", ""])
def test_unclear(value):
    rows, warning = read(f'Date,Details,Debit,Credit\n31/02/25,Tea,"{value}",\n')
    assert warning and rows[0]["check"] and not rows[0]["amount"] and not rows[0]["date"]


def test_limits_and_bad_formats():
    for raw in (b"", b"not a file", b"\xff", b"Date,Details,Amount\n" + b"1/1/25,Tea,20\n"*301):
        with pytest.raises(Problem):
            csv_rows(raw)
