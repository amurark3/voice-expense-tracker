"""Made-up exports in the layouts of Indian banks and payment apps.

Written from what is generally known about these files, not copied from real ones. Every name and number is invented.
Each sample holds the same payments as far as its layout can show them, so one list of answers serves all.
"""
import csv
import io
from datetime import date

from tests.workbooks import xls, xlsx

# day in April 2025, who, paise, money in?, reason
SWIGGY, PERSON, SALARY = (2, "Swiggy", 34050, False, ""), (3, "Ravi Kumar", 150000, False, ""), (1, "Acme", 4200000, True, "")
CASH, SHOP = (4, "ATM", 200000, False, "cash"), (5, "Dmart", 123456, False, "")
FULL = [SALARY, SWIGGY, PERSON, CASH, SHOP]
START, BALANCES = 1000000, []
for _day, _name, _paise, _into, _reason in FULL:
    START += _paise if _into else -_paise
    BALANCES.append(START)


def money(paise):
    """1,23,456.70"""
    whole, rest = divmod(paise, 100)
    head, tail = str(whole)[:-3], str(whole)[-3:]
    pairs = []
    while head:
        head, pair = head[:-2], head[-2:]
        pairs.insert(0, pair)
    return ",".join([*pairs, tail]) + f".{rest:02}"


def lines(texts, layout):
    """layout(day, text, debit, credit, balance) -> the cells of one line"""
    return [layout(date(2025, 4, day), text, "" if into else money(paise), money(paise) if into else "", money(balance))
            for (day, _, paise, into, _), text, balance in zip(FULL, texts, BALANCES)]


def table(rows, delimiter=",", encoding="utf-8", quoting=csv.QUOTE_MINIMAL):
    out = io.StringIO()
    csv.writer(out, delimiter=delimiter, quoting=quoting, lineterminator="\r\n").writerows(rows)
    return out.getvalue().encode(encoding)


def sbi():
    """Named .xls, but text with tabs."""
    texts = ["   BY TRANSFER-NEFT*ICIC0000001*N091250001*ACME PVT LTD--", "   TO TRANSFER-UPI/DR/412345678901/SWIGGY/YESB/swiggy@ybl/Pay--",
             "   TO TRANSFER-UPI/DR/412345678902/RAVI KUMAR/HDFC/9876543210/Rent--", "   ATM WDL-ATM CASH 5094 MG ROAD BANGALORE--",
             "   by debit card-OTHPG 509412345678 DMART--"]
    rows = lines(texts, lambda d, t, out, into, left: [f"{d.day} {d:%b %Y}", f"{d.day} {d:%b %Y}", t, "TRANSFER TO 4897691162091 /", "5094",
                                                       f" {out} ", f" {into} ", f" {left} "])
    head = [["Account Name       :", "Mrs. RANI DAS"], ["Address            :", "12 LAKE ROAD"], ["Account Number     :", "_00000012345678901"],
            ["Balance as on 1 Apr 2025", ": 10,000.00"], ["Start Date         :", "_1 Apr 2025"], [""],
            ["Txn Date", "Value Date", "Description", "Ref No./Cheque No.", "Branch Code", "        Debit", "Credit", "Balance"]]
    return table([*head, *rows, ["**This is a computer generated statement and does not require a signature"]], "\t", quoting=csv.QUOTE_MINIMAL)


def hdfc():
    """A real old workbook with lines of stars and a summary below."""
    texts = ["NEFT CR-ICIC0SF0002-ACME PRIVATE LIMITED-RANI DAS-ICICN52025040112345678", "UPI-SWIGGY-SWIGGY8@YBL-YESB0000001-412345678901-UPI",
             "UPI-RAVI KUMAR-9876543210@OKICICI-ICIC0000001-412345678902-RENT", "ATW-416021XXXXXX1234-S1ANMU12-MUMBAI",
             "POS 416021XXXXXX1234 DMART"]
    rows = [[f"{d:%d/%m/%y}", t, "0000412345678901", f"{d:%d/%m/%y}", *(float(v.replace(",", "")) if v else "" for v in (out, into, left))]
            for d, t, out, into, left in lines(texts, lambda *cells: cells)]
    stars = ["*" * 8, "*" * 36, "*" * 10, "*" * 8, "*" * 18, "*" * 18, "*" * 18]
    return xls([["HDFC BANK Ltd.", "", "", "", "Page No .: 1"], ["MRS RANI DAS", "", "", "", "Account Branch : LAKE ROAD"],
                ["Account No : 50100000000000"], ["Statement From : 01/04/2025 To : 30/04/2025"], stars,
                ["Date", "Narration", "Chq./Ref.No.", "Value Dt", "Withdrawal Amt.", "Deposit Amt.", "Closing Balance"], stars, *rows, stars,
                ["STATEMENT SUMMARY  :-"], ["Opening Balance", "", "Dr Count", "Cr Count", "Debits", "Credits", "Closing Bal"],
                [10000.0, "", 4, 1, 5075.06, 42000.0, 46924.94], ["Generated On: 01-May-2025 10:20:30"]])


def hdfc_text():
    """The file with commas, whose headings are padded and whose long narrations go on in the next line."""
    texts = ["NEFT CR-ICIC0SF0002-ACME PRIVATE LIMITED-RANI DAS", "UPI-SWIGGY-SWIGGY8@YBL-YESB0000001-", "UPI-RAVI KUMAR-RAVIK@OKSBI-SBIN0000001-4123",
             "NWD-416021XXXXXX1234-S1ANMU12-MUMBAI", "POS 416021XXXXXX1234 DMART"]
    more = ["", "412345678901-UPI", "45678902-RENT", "", ""]
    rows = []
    for row, rest in zip(lines(texts, lambda d, t, out, into, left: [
            f"  {d:%d/%m/%y}  ", t, f"{d:%d/%m/%y}", (out or "0.00").replace(",", ""), (into or "0.00").replace(",", ""), "0000412345678901",
            left.replace(",", "")]), more):
        rows += [row] + ([["", rest, "", "", "", "", ""]] if rest else [])
    return table([["  Date     ", "Narration            ", "Value Dat", "Debit Amount       ", "Credit Amount      ", "Chq/Ref Number   ", "Closing Balance"], *rows])


def icici():
    """A workbook that starts in the second column and has a legend below."""
    texts = ["NEFT-CITIN25412345678-ACME PVT LTD-SALARY-0001-CITI0000001", "UPI/412345678901/Payment from Ph/swiggy@ybl/YES BANK LIMITE/YBL1234abcd",
             "MMT/IMPS/412345678902/rent/RAVI KUMAR/HDFC0000001", "NFS/CASH WDL/412345678903/LAKE ROAD/01-04-25", "VPS/DMART/202504051220/509412345678/MUMBAI"]
    rows = [["", n, *row] for n, row in enumerate(lines(texts, lambda d, t, out, into, left: [
        f"{d:%d/%m/%Y}", f"{d:%d/%m/%Y}", "-", t, *(float((v or "0").replace(",", "")) for v in (out, into, left))]), 1)]
    return xlsx([["", "DETAILED STATEMENT"], [], ["", "Account Number", "", "000000000000 ( INR )  - RANI DAS"], ["", "Transaction Date from", "", "01/04/2025", "to", "30/04/2025"],
                 ["", "S No.", "Value Date", "Transaction Date", "Cheque Number", "Transaction Remarks", "Withdrawal Amount (INR )", "Deposit Amount (INR )", "Balance (INR )"],
                 *rows, [], ["", "Legends Used in Account Statement"], ["", "VPS - Visa Point of Sale Transaction"]])


def axis():
    texts = ["NEFT/N091250001/ACME PVT LTD/CITI BANK/SALARY", "UPI/P2M/412345678901/SWIGGY/UPI/YES BANK", "IMPS/P2A/412345678902/RAVI KUMAR/HDFCBANK/X1234/rent",
             "ATM-CASH/LAKE ROAD/MUMBAI/040425", "POS/DMART/MUMBAI/050425/12:20:30"]
    rows = lines(texts, lambda d, t, out, into, left: [f"{d:%d-%m-%Y}", "-", t, out or " ", into or " ", left, "248"])
    return table([["Name :- RANI DAS"], ["Joint Holder :- -"], ["12 LAKE ROAD"], ["Customer ID :- 900000000"], ["IFSC Code :- UTIB0000248"],
                  ["Statement of Account No - 900000000000000 for the period (From : 01-04-2025 To : 30-04-2025)"], [],
                  ["Tran Date", "CHQNO", "PARTICULARS", "DR", "CR", "BAL", "SOL"], ["", "", "OPENING BALANCE", "", "", "10,000.00", ""], *rows,
                  ["", "", "TRANSACTION TOTAL", "5,075.06", "42,000.00", "", ""], ["", "", "CLOSING BALANCE", "", "", "46,924.94", ""],
                  ["Unless the constituent notifies the bank immediately of any discrepancy, it will be taken that he has found it correct."],
                  ["Legends :"], ["ICONN - Transaction through Internet Banking"]])


def kotak():
    """Dr / Cr is printed twice: for the amount and for the balance."""
    texts = ["NEFT CITIN25412345678 ACME PVT LTD", "UPI/SWIGGY/412345678901/Payment from PhonePe", "UPI/RAVI KUMAR/412345678902/rent", "ATL/1234/900000/LAKE ROAD MUMBAI040425/12:20",
             "PCD/1234/DMART/MUMBAI050425/12:20"]
    rows = [[n, *row] for n, row in enumerate(lines(texts, lambda d, t, out, into, left: [
        f"{d:%d-%m-%Y}", t, "UPI-412345678901", out or into, "DR" if out else "CR", left, "CR"]), 1)]
    return table([["Account Statement"], ["RANI DAS", "", "", "", "Cust. Reln. No.", "900000000"], ["Period", "From 01/04/2025 To 30/04/2025"], [],
                  ["Sl. No.", "Date", "Description", "Chq / Ref number", "Amount", "Dr / Cr", "Balance", "Dr / Cr"], *rows, [],
                  ["Opening balance", "", "", "", "10,000.00"], ["Closing balance", "", "", "", "46,924.94"],
                  ["You may call our 24-hour Customer Contact Centre at our number 1860 000 0000"]], encoding="cp1252")


def pnb():
    """The newest line comes first and the balance carries Cr."""
    texts = ["NEFT_IN:null//N091250001/ACME PVT LTD", "UPI/DR/412345678901/SWIGGY/YESB/swiggy@ybl/Pay", "UPI/DR/412345678902/RAVI KUMAR/HDFC/**43210@ybl/rent",
             "ATM WDL/412345678903/LAKE ROAD", "POS/412345678904/DMART/MUMBAI"]
    rows = lines(texts, lambda d, t, out, into, left: ["S" + str(d.day) * 7, f"{d:%d-%m-%Y}", t, "LAKE ROAD", "", out, into, left + " Cr."])
    return table([["Account Statement for Account Number 0000000000000000"], ["Branch Name:", "LAKE ROAD"], ["Customer Name:", "RANI DAS"],
                  ["Statement Period : 01-04-2025 to 30-04-2025"],
                  ["Txn No.", "Txn Date", "Description", "Branch Name", "Cheque No.", "Dr Amount", "Cr Amount", "Balance"], *rows[::-1],
                  ["Page Total", "", "", "", "", "5,075.06", "42,000.00", ""]], encoding="utf-8-sig")


def baroda():
    """An HTML table named .xls."""
    texts = ["NEFT-CITIN25412345678-ACME PVT LTD", "UPI/412345678901/12:20:31/UPI/swiggy@ybl/Pay", "IMPS/P2A/412345678902/RAVI KUMAR/rent",
             "ATM/CASH/412345678903/LAKE ROAD", "POS/DMART/412345678904/MUMBAI"]
    rows = lines(texts, lambda d, t, out, into, left: [f"{d:%d-%m-%Y}", f"{d:%d-%m-%Y}", t, "", out or "-", into or "-", left + "Cr"])
    body = "".join("<tr>" + "".join(f"<td nowrap>{c}</td>" for c in row) + "</tr>" for row in rows)
    return ("<html><head><style>td {color: red}</style></head><body><table border=1><tr><td colspan=7>Account Statement from 01/04/2025 to 30/04/2025</td></tr>"
            "<tr><td>Account Holder Name :</td><td>RANI&nbsp;DAS</td></tr><tr><th>TRAN DATE<th>VALUE DATE<th>NARRATION<th>CHQ.NO.<th>WITHDRAWAL(DR)"
            f"<th>DEPOSIT(CR)<th>BALANCE(INR)</tr><tr><td>01-04-2025<td><td>Opening Balance<td><td><td><td>10,000.00Cr</tr>{body}</table></body></html>").encode()


def canara():
    """Every cell is written as a formula, so that Excel leaves it alone."""
    texts = ["NEFT CR-CITI0000001-ACME PVT LTD-N091250001", "UPI/DR/412345678901/SWIGGY/YESB/**iggy@ybl/Payment//YBL1234/02/04/2025 12:22:31",
             "UPI/DR/412345678902/RAVI KUMAR/HDFC/**43210@ybl/rent//YBL1235/03/04/2025 12:22:31", "ATM CASH-412345678903-LAKE ROAD", "POS PURCHASE-DMART-412345678904"]
    rows = lines(texts, lambda d, t, out, into, left: [f"{d:%d-%m-%Y} 12:22:31", f"{d:%d %b %Y}", "", t, "33", out, into, left])
    text = ["Current & Saving Account Statement", 'Account Holders Name,="RANI DAS"', 'Opening Balance,="Rs. 10,000.00"', "",
            "Txn Date,Value Date,Cheque No.,Description,Branch Code,Debit,Credit,Balance,"]
    text += [",".join('="' + c + '"' if "," not in c else '"=""' + c + '"""' for c in row) + "," for row in rows]
    return "\r\n".join(text).encode()


def union():
    """One amount column, with (Dr) or (Cr) behind the number."""
    texts = ["NEFT:ACME PVT LTD CITIN25412345678", "UPIAR/412345678901/DR/SWIGGY/YESB/swiggy@ybl", "UPIAR/412345678902/DR/RAVI KUMA/HDFC/98765",
             "ATM/CASH WDL/LAKE ROAD", "POS:DMART/MUMBAI"]
    rows = lines(texts, lambda d, t, out, into, left: [f"{d:%d/%m/%Y}", "S1234567" + str(d.day), t, f"{out} (Dr)" if out else f"{into} (Cr)", left + " (Cr)"])
    return table([["Statement of Account"], ["Name", "RANI DAS"], ["Date", "Transaction Id", "Remarks", "Amount(Rs.)", "Balance(Rs.)"], *rows], encoding="utf-16")


def idfc():
    """Dates and amounts are real dates and numbers."""
    texts = ["NEFT/CITIN25412345678/ACME PVT LTD/SALARY", "UPI/MOB/412345678901/SWIGGY/Pay", "UPI/MOB/412345678902/RAVI KUMAR/rent", "ATM-CASH WDL/LAKE ROAD/MUMBAI", "POS/DMART/MUMBAI"]
    rows = [[d, d, t, "", *(float(v.replace(",", "")) if v else "" for v in (out, into, left))] for d, t, out, into, left in lines(texts, lambda *cells: cells)]
    return xlsx([["ACCOUNT STATEMENT"], ["CUSTOMER NAME", "RANI DAS"], ["ACCOUNT NO", "10000000000"],
                 ["Transaction Date", "Value Date", "Particulars", "Cheque No.", "Debit", "Credit", "Balance"],
                 ["Opening Balance", "", "", "", "", "", 10000.0], *rows, ["Total", "", "", "", 5075.06, 42000.0, ""]], shared=False)


def indusind():
    texts = ["N/CITIN25412345678/ACME PVT LTD/SALARY", "UPI/412345678901/DR/SWIGGY/YESB/swiggy@ybl/", "UPI/412345678902/DR/RAVI KUMAR/HDFC/9876543210/", "CASH WITHDRAWAL LAKE ROAD MUMBAI",
             "PCI/1234/DMART/MUMBAI/050425"]
    kinds = ["Transfer Credit", "Transfer Debit", "Transfer Debit", "Withdrawal", "Debit"]
    rows = [[d, kind, t, out, into, left] for (d, t, out, into, left), kind in zip(lines(texts, lambda d, *rest: [f"{d.day:02} {d:%b %Y}", *rest]), kinds)]
    return table([["Account Statement"], ["Generation Date : 01 May 2025"], ["Date", "Type", "Description", "Debit", "Credit", "Balance"], *rows], ";", "utf-16-le")


def yes():
    texts = ["NEFT Cr-CITI0000001-ACME PVT LTD-RANI DAS-CITIN25412345678", "UPI/412345678901/From:rani@okaxis/To:swiggy@ybl/Payment from PhonePe", "UPI/412345678902/RAVI KUMAR/rent",
             "ATM WDL/LAKE ROAD/MUMBAI", "POS-DMART-509412345678"]
    return table([["Transaction details for your account number 000000000000000"], ["Primary Holder", "RANI DAS"],
                  ["Transaction Date", "Value Date", "Cheque No/Reference No", "Description", "Withdrawals", "Deposits", "Running Balance"],
                  *lines(texts, lambda d, t, out, into, left: [f"{d:%d-%b-%Y}", f"{d:%d-%b-%Y}", "412345678901", t, out, into, left])], "|")


def paytm():
    """The first sheet is only a summary."""
    rows = [["02/04/2025", "12:20:31", "Paid to Swiggy", "swiggy@ybl", "HDFC Bank - 34", "-340.50", "412345678901", "ORD1", "", "#Food", ""],
            ["03/04/2025", "09:00:00", "Money sent to Ravi Kumar", "9876543210@ptsbi", "HDFC Bank - 34", "-1,500.00", "412345678902", "", "rent", "#Money Transfer", ""],
            ["05/04/2025", "19:00:00", "Paid to DMART", "dmart@paytm", "HDFC Bank - 34", "-1,234.56", "412345678903", "", "", "#Groceries", ""]]
    return xlsx([["Paytm Statement for", "1 APR'25 - 30 APR'25"], ["RANI DAS", "9876500000"], ["Total Money Paid", "- Rs.3,075.06", "3 Payments made"],
                 ["Total Money Received", "+ Rs.0.00"]],
                [["Date", "Time", "Transaction Details", "Other Transaction Details (UPI ID or A/c No)", "Your Account", "Amount", "UPI Ref No.", "Order ID", "Remarks", "Tags", "Comment"], *rows])


def phonepe():
    rows = [["Apr 05, 2025\n07:00 PM", "Paid to DMART", "DEBIT", "₹1,234.56"], ["Apr 03, 2025\n09:00 AM", "Paid to RAVI KUMAR", "DEBIT", "₹1,500"],
            ["Apr 02, 2025\n12:20 PM", "Paid to SWIGGY", "DEBIT", "₹340.50"]]
    return table([["Transaction Statement for 9876500000"], ["Apr 01, 2025 - Apr 30, 2025"], ["Date", "Transaction Details", "Type", "Amount"], *rows,
                  ["Page 1 of 1"], ["This is an automatically generated statement."]])


def google_pay():
    rows = [["02 Apr, 2025 12:20 PM", "Paid to Swiggy UPI Transaction ID: 412345678901 Paid by HDFC Bank 1234", "₹340.50"],
            ["03 Apr, 2025 09:00 AM", "Paid to Ravi Kumar UPI Transaction ID: 412345678902 Paid by HDFC Bank 1234", "₹1,500"],
            ["05 Apr, 2025 07:00 PM", "Paid to DMART UPI Transaction ID: 412345678903 Paid by HDFC Bank 1234", "₹1,234.56"]]
    return table([["Transaction statement"], ["9876500000, rani@example.com"], ["Date & time", "Transaction details", "Amount"], *rows])


BANKS = {f.__name__: f for f in (sbi, hdfc, hdfc_text, icici, axis, kotak, pnb, baroda, canara, union, idfc, indusind, yes)}
APPS = {f.__name__: f for f in (paytm, phonepe, google_pay)}
