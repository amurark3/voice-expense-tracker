from datetime import date

import pytest

from app.statement_files import file_rows
from app.statement_rows import Problem, merchant, prepare

TODAY = date(2026, 6, 9)


def read(text):
    return prepare(file_rows(text.encode()), TODAY)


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
            file_rows(raw)


def test_paired_reversal_and_same_day_independent_payments():
    rows, warning = read("""Date,Details,Withdrawal (Dr),Deposit (Cr),Transaction ID,Balance
01/02/25,UPI-SWIGGY,50,,tx12,950
01/02/25,UPI-SWIGGY,50,,tx13,900
02/02/25,UPI REVERSAL,,50,tx13,950
""")
    assert not warning
    assert [r["reason"] for r in rows] == ["", "failed", "failed"]
    assert len(set(r["source"] for r in rows)) == 3


def test_status_and_sign_safety():
    rows, warning = read("""Transaction Date,Transaction Details,Amount (INR),Transaction Type,Status
01/03/25,Paid to Tea,-₹20,Money Sent,Success
02/03/25,UPI/SWIGGY,10,Debit,Processing
03/03/25,UPI/CAFE,90,Debit,Unknown
04/03/25,UPI/RAJU,45,Money Received,Completed
05/03/25,POS/SHOP,-25 Cr,,Success
""")
    assert warning and not rows[0]["check"] and rows[0]["amount"] == 2000
    assert rows[1]["reason"] == "failed" and rows[2]["check"]
    assert rows[3]["reason"] == "incoming" and rows[4]["check"]


def test_signs_on_one_day_use_balance_in_both_orders():
    head = "Date,Details,Amount,Balance\n"
    rows, warn = read(head + "1/4/25,Milk,30,120\n1/4/25,Tea,-30,150\n")
    assert not warn and not rows[0]["check"] and not rows[0]["reason"]


def test_compressed_page_dictionaries_and_refusal():
    import zlib
    from app.statement_pdf import check_pdf
    start = b"%PDF-1.7\n<</Type/ObjStm /Filter/FlateDecode>>stream\n"
    end = b"\nendstream\n%%EOF"
    for size in (1, 10, 11):
        data = start + zlib.compress(b"<</Type/Page>>"*size) + end
        if size > 10:
            with pytest.raises(Problem, match="limit"):
                check_pdf(data)
        else:
            check_pdf(data)
    with pytest.raises(Problem, match="format"):
        check_pdf(start + b"bad" + end)
