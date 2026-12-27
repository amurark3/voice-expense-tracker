"""The right day, the right direction and only payments, in files that were changed on the way."""
from datetime import date

import pytest

from app.statement_files import file_rows
from app.statement_rows import prepare
from tests.workbooks import xlsx

HEAD = ["Date", "Narration", "Debit", "Credit", "Balance"]


def read(data):
    if isinstance(data, list):
        data = "\n".join(",".join(map(str, row)) for row in data).encode()
    rows, _ = prepare(file_rows(data), date(2025, 6, 30))
    return rows


def days(rows):
    return [r["date"][5:] for r in rows]


def test_month_first_when_the_file_shows_it():
    rows = read([HEAD, ["04/02/2025", "SWIGGY", 100, "", 900], ["04/05/2025", "DMART", 100, "", 800], ["04/13/2025", "UBER", 100, "", 700]])
    assert days(rows) == ["04-02", "04-05", "04-13"] and not any(r["check"] for r in rows)


def test_month_first_when_only_the_order_shows_it_is_to_be_checked():
    lines = [["04/02/2025", "SWIGGY", 100, "", 900], ["04/05/2025", "DMART", 100, "", 800], ["05/01/2025", "UBER", 100, "", 700]]
    for order in (lines, lines[::-1]):
        rows = read([HEAD, *order])
        assert sorted(days(rows)) == ["04-02", "04-05", "05-01"] and all(r["check"] for r in rows)
    usual = read([HEAD, ["04/02/2025", "SWIGGY", 100, "", 900], ["05/02/2025", "DMART", 100, "", 800]])
    assert days(usual) == ["02-04", "02-05"] and not any(r["check"] for r in usual)


def test_days_that_excel_turned_round():
    """An American Excel reads 01/04/2025 as January 4 and leaves 13/04/2025 as text."""
    rows = read(xlsx([HEAD, [date(2025, 1, 4), "SWIGGY", 100, "", 900], [date(2025, 12, 4), "DMART", 100, "", 800],
                      ["13/04/2025", "UBER", 100, "", 700]]))
    assert days(rows) == ["04-01", "04-12", "04-13"] and not any(r["check"] for r in rows)


def test_days_as_the_numbers_of_excel():
    rows = read(xlsx([HEAD, [45749, "SWIGGY", 100, "", 900], [45750.51, "DMART", 100, "", 800], [45751, "", 200, 0, 800]]))
    assert days(rows) == ["04-02", "04-03"]


@pytest.mark.parametrize("text", ["2025/04/02", "2nd Apr 2025", "Wed, 02 Apr 2025", "2 April 2025"])
def test_more_ways_to_print_a_day(text):
    assert days(read([HEAD, ['"' + text + '"', "SWIGGY", 100, "", 900]])) == ["04-02"]


def test_hidden_and_repeated_sheets_do_not_double_the_money():
    sheet = [HEAD[:4], ["02/04/2025", "SWIGGY", 100, ""], ["02/04/2025", "SWIGGY", 100, ""]]
    assert len(read(xlsx(sheet, sheet))) == 2
    space = "http://schemas.openxmlformats.org/"
    book = (f'<workbook xmlns="{space}spreadsheetml/2006/main" xmlns:r="{space}officeDocument/2006/relationships"><sheets>'
            '<sheet name="A" sheetId="1" r:id="rId1"/><sheet name="B" sheetId="2" state="hidden" r:id="rId2"/></sheets></workbook>')
    links = (f'<Relationships xmlns="{space}package/2006/relationships"><Relationship Id="rId1" Target="worksheets/sheet1.xml"/>'
             '<Relationship Id="rId2" Target="/xl/worksheets/sheet2.xml"/></Relationships>')
    other = [HEAD[:4], ["03/04/2025", "OLA", 50, ""]]
    rows = read(xlsx(sheet, other, extra={"xl/workbook.xml": book, "xl/_rels/workbook.xml.rels": links}))
    assert [r["item"] for r in rows] == ["Swiggy", "Swiggy"]


def test_sheets_with_the_newest_month_first():
    head = ["Date", "Narration", "Amount", "Balance"]
    rows = read(xlsx([head, ["02/05/2025", "SWIGGY", 100, 800], ["03/05/2025", "OLA", 100, 700]],
                     [head, ["02/04/2025", "ZEPTO", 50, 950], ["03/04/2025", "DMART", 50, 900]]))
    assert days(rows) == ["04-02", "04-03", "05-02", "05-03"]
    assert [r["credit"] for r in rows[1:]] == [False] * 3 and not any(r["check"] for r in rows[1:])


@pytest.mark.parametrize("text", [
    "To Opening Balance", "BY OPENING BALANCE", "OPENING BALANCE B/F", "Op Bal", "Opening Bal.", "Closing Balance C/F", "Closing Balance :",
    "Opening Balance as on 01/04/2025"])
def test_balances_are_no_payments(text):
    for amounts in ([1000, "", 1000], ["", 1000, 1000]):
        rows = read([HEAD, ["01/04/2025", text, *amounts], ["02/04/2025", "SWIGGY", 100, "", 900]])
        assert [r["item"] for r in rows] == ["Swiggy"]


def test_the_foot_of_a_page_is_not_part_of_a_name():
    rows = read([["No", "Description", "Date", "Debit", "Credit"], [1, "DMART", "02/04/2025", 20, ""], ["", "Page 1 of 3", "", "", ""],
                 ["", "This is a computer generated statement", "", "", ""], [2, "MILK", "03/04/2025", 20, ""]])
    assert [r["item"] for r in rows] == ["Dmart", "Milk"]


def test_withdrawals_and_deposits_in_one_column():
    rows = read([["Date", "Description", "Withdrawal (Dr)/Deposit (Cr)", "Balance"], ["02-04-2025", "SWIGGY", "340.50(Dr)", "1000.00(Cr)"],
                 ["03-04-2025", "ACME", "500.00(Cr)", "1500.00(Cr)"]])
    assert [(r["amount"], r["credit"], r["check"]) for r in rows] == [(34050, False, False), (50000, True, False)]


def test_a_reference_that_says_nothing_does_not_join_two_payments():
    rows = read([[*HEAD[:4], "Ref No"], *[["02/04/2025", "TEA", 20, "", "NA"]] * 2])
    assert rows[0]["source"] != rows[1]["source"]
    again = read([[*HEAD[:4], "Ref No"], *[["02/04/2025", "TEA", 20, "", "412345678901"]] * 2])
    assert [r["reason"] for r in again] == ["", "duplicate"]


def test_a_negative_withdrawal_among_others_is_to_be_checked():
    rows = read([HEAD[:4], ["02/04/2025", "SWIGGY", -100, ""], ["03/04/2025", "OLA", 100, ""]])
    assert [r["check"] for r in rows] == [True, False]
    assert not any(r["check"] for r in read([HEAD[:4], ["02/04/2025", "SWIGGY", -100, ""], ["03/04/2025", "OLA", "\u2212100", ""]]))
