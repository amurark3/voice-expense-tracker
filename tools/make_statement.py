"""Write an invented two-page bank statement, matching CSV and answer sheet, using only Python."""
import argparse
import csv
import json
from pathlib import Path

# Day in April 2025, printed narration, signed paise, expected clean name, reason to leave out.
SAMPLE = [
    (1, "NEFT-SALARY-APR", 4200000, "Salary", "incoming"),
    (1, "UPI-SWIGGY-food@ybl-71001", -34150, "Swiggy", ""),
    (2, "UPI/DR/71002/CHAAYOS/ICIC", -8500, "Chaayos", ""),
    (3, "ATM WDL/ORCHARD ROAD", -200000, "ATM Wdl", "cash"),
    (3, "UPI-ZEPTO-shop@ybl-71003", -72925, "Zepto", ""),
    (4, "IMPS-SELF TRANSFER-SAVINGS", -400000, "Self", "self"),
    (5, "UPI/DR/71004/UBER/AXIS", -11200, "Uber", ""),
    (5, "UPI-CHAAYOS-tea@ybl-71005", -8500, "Chaayos", ""),
    (6, "CREDIT CARD PAYMENT-XX1122", -289030, "Credit Card", "card"),
    (7, "UPI-SWIGGY-FAILED-71006", -42000, "Swiggy", "failed"),
    (7, "UPI-SWIGGY-REVERSAL-71006", 42000, "Swiggy", "failed"),
    (8, "POS-DMART-71007", -145500, "Dmart", ""),
    (9, "UPI/DR/71008/CHAAYOS", -10900, "Chaayos", ""),
    (9, "UPI/DR/71009/RAPIDO", -7900, "Rapido", ""),
    (10, "UPI-ZEPTO-REFUND-71010", 15900, "Zepto", "refund"),
    (11, "UPI-AIRTEL-phone@ybl-71011", -34900, "Airtel", ""),
    (12, "POS-APOLLO PHARMACY", -26475, "Apollo Pharmacy", ""),
    (13, "UPI-SWIGGY-food@ybl-71012", -21600, "Swiggy", ""),
    (14, "UPI/DR/71013/IRCTC", -134000, "IRCTC", ""),
    (15, "UPI/DR/71014/CHAAYOS", -8500, "Chaayos", ""),
]
HEAD = ["Date", "Narration", "Withdrawal Amt.", "Deposit Amt.", "Closing Balance"]


def money(paise):
    whole, fraction = divmod(paise, 100)
    lakhs, rest = divmod(whole, 100000)
    value = f"{lakhs},{rest//1000:02},{rest%1000:03}" if lakhs else f"{rest:,}"
    return f"{value}.{fraction:02}"


def printed():
    balance = 12949700
    for day, text, signed, _, _ in SAMPLE:
        balance += signed
        yield [f"{day:02}/04/2025", text, money(-signed) if signed < 0 else "",
               money(signed) if signed > 0 else "", money(balance)]


def answers():
    rows = [dict(date=f"2025-04-{d:02}", item=item, amount=abs(amount), reason=reason, selected=not reason)
            for d, _, amount, item, reason in SAMPLE]
    chosen = [r["amount"] for r in rows if r["selected"]]
    return dict(sample=True, unit="paise", rows=rows, selected=len(chosen), total=sum(chosen))


def _page(number, rows):
    commands = []

    def text(x, y, size, value):
        commands.append(f"BT /F {size} Tf {x} {y} Td ({value}) Tj ET")

    commands.append("0.55 0.08 0.13 rg 0 754 595 88 re f 1 g")
    text(32, 801, 19, "SAMPLE  /  RIVERSTONE DEMO BANK")
    text(32, 775, 11, "Invented transactions for testing only. No real account.")
    commands.append("0.1 0.15 0.25 rg")
    text(32, 720, 14, "Savings account    XXXX 0000                  INR")
    text(32, 695, 10, f"01 Apr - 15 Apr 2025                         Page {number} of 2")
    text(32, 658, 9, "Date        Narration                             Debit       Credit          Balance")
    for i, (day, item, debit, credit, balance) in enumerate(rows):
        y = 614 - 46 * i
        commands.append(f"0.78 G 32 {y+26} m 563 {y+26} l S")
        text(32, y, 9, f"{day}  {item:<32}{debit:>11}{credit:>13}{balance:>17}")
    text(32, 132, 10, "Continued on page 2" if number == 1 else "End of statement")
    text(32, 52, 9, "SAMPLE ONLY   /   This document is not proof of payment.")
    return ("\n".join(commands) + "\n").encode("ascii")


def pdf():
    objects = [b"<< /Type /Catalog /Pages 2 0 R >>", b"<< /Type /Pages /Kids [4 0 R 6 0 R] /Count 2 >>",
               b"<< /Type /Font /Subtype /Type1 /BaseFont /Courier >>"]
    rows = list(printed())
    for number, block in enumerate((rows[:10], rows[10:]), 1):
        content = _page(number, block)
        objects.append(b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] "
                       b"/Resources << /Font << /F 3 0 R >> >> /Contents %d 0 R >>" % (number*2+3))
        objects.append(b"<< /Length %d >>\nstream\n" % len(content) + content + b"endstream")
    output = bytearray(b"%PDF-1.4\n")
    offsets = []
    for i, obj in enumerate(objects, 1):
        offsets.append(len(output))
        output.extend(b"%d 0 obj\n" % i + obj + b"\nendobj\n")
    start = len(output)
    output.extend(b"xref\n0 8\n0000000000 65535 f \n")
    for offset in offsets:
        output.extend(b"%010d 00000 n \n" % offset)
    output.extend(b"trailer\n<< /Size 8 /Root 1 0 R >>\nstartxref\n%d\n%%%%EOF\n" % start)
    return bytes(output)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--folder", type=Path, default=Path("sample-statement"))
    folder = parser.parse_args(argv).folder
    folder.mkdir(parents=True, exist_ok=True)
    with (folder / "sample.csv").open("w", encoding="utf-8", newline="") as file:
        writer = csv.writer(file)
        writer.writerow(["SAMPLE ONLY - Riverstone Demo Bank - invented transactions"])
        writer.writerow(HEAD)
        writer.writerows(printed())
    (folder / "sample.pdf").write_bytes(pdf())
    (folder / "truth.json").write_text(json.dumps(answers(), indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
