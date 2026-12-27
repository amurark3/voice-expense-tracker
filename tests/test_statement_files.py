"""Files that are not what they say, that are locked, broken or meant to do harm."""
import time
from datetime import date

import pytest

from app.statement_files import file_rows
from app.statement_rows import LIMIT, Problem, prepare
from tests.bank_samples import table
from tests.calls import code, join
from tests.test_statement_api import start
from tests.workbooks import MAIN, ole, xls, xlsx

HEAD = ["Date", "Narration", "Withdrawal", "Deposit", "Balance"]
ROW = ["02/04/2025", "UPI/DR/412345678901/SWIGGY/YESB/swiggy@ybl/Pay", "340.50", "", "1000.00"]


def refused(data, reason):
    with pytest.raises(Problem) as error:
        file_rows(data)
    assert str(error.value) == reason


def only(data):
    [row] = prepare(file_rows(data), date(2025, 5, 1))[0]
    return row["date"], row["item"], row["amount"], row["check"]


SWIGGY = ("2025-04-02", "Swiggy", 34050, False)


@pytest.mark.parametrize("encoding", ["utf-8", "utf-8-sig", "utf-16", "utf-16-le", "utf-16-be", "cp1252"])
def test_encodings(encoding):
    assert only(table([["Café Bank – statement"], HEAD, ROW], encoding=encoding)) == SWIGGY


def test_kinds_of_excel_are_told_by_what_is_in_them():
    amounts = [ROW[0], ROW[1], 340.5, "", 1000.0]
    xml = ('<?xml version="1.0"?><Workbook xmlns="urn:schemas-microsoft-com:office:spreadsheet" '
           'xmlns:ss="urn:schemas-microsoft-com:office:spreadsheet"><Worksheet ss:Name="a"><Table><Row>'
           + "".join(f"<Cell><Data>{h}</Data></Cell>" for h in HEAD) + f"</Row><Row><Cell><Data>{ROW[0]}</Data></Cell><Cell><Data>{ROW[1]}"
           '</Data></Cell><ss:Cell><Data>340.50</Data></ss:Cell><Cell ss:Index="5"><Data>1000</Data></Cell></Row></Table></Worksheet></Workbook>')
    for data in (xls([HEAD, amounts]), xlsx([HEAD, amounts]), xlsx([HEAD, [date(2025, 4, 2), *amounts[1:]]], shared=False), xml.encode()):
        assert only(data) == SWIGGY


def test_a_formula_is_only_text():
    risky = '=HYPERLINK("http://example.com","SWIGGY")'
    sheet = MAIN.format("worksheet", '<sheetData><row>' + "".join(f'<c t="str"><v>{h}</v></c>' for h in HEAD) + '</row><row><c t="str"><v>02/04/2025</v></c>'
                        '<c t="str"><f>CMD("x")</f><v>Swiggy</v></c><c><f>1+1</f><v>340.5</v></c><c/><c><v>1000</v></c></row></sheetData>')
    assert only(xlsx([], extra={"xl/worksheets/sheet1.xml": sheet})) == SWIGGY
    assert not any(c in only(table([HEAD, [ROW[0], risky, *ROW[2:]]]))[1] for c in '="/(')


@pytest.mark.parametrize("data", [xls([HEAD, ROW], locked=True), ole({"EncryptionInfo": b"x", "EncryptedPackage": b"x"})],
                         ids=["old", "new"])
def test_excel_files_with_a_password(make, data):
    refused(data, "locked")
    client = make()
    join(client)
    assert code(start(client, data), 422) == "statement_locked"


def test_bombs_entities_and_broken_files():
    long = "A" * (9 * 1024 * 1024)
    entity = '<!DOCTYPE x [<!ENTITY a SYSTEM "file:///etc/passwd">]>' + MAIN.format("sst", "<si><t>&a;</t></si>")
    good = xlsx([HEAD, ROW])
    refused(xlsx([HEAD, ROW], extra={"xl/worksheets/sheet2.xml": long}), "limit")
    refused(xlsx([HEAD, ROW], shared=False, extra={"xl/sharedStrings.xml": entity}), "format")
    refused(xlsx([HEAD, ROW], extra={f"x{n}": "" for n in range(501)}), "format")
    refused(good[:300], "format")
    refused(good[:200] + b"\0" * 50 + good[250:], "format")
    refused(b"PK\x03\x04 private words", "format")
    refused(ole({"Other": b"private"}), "format")
    refused(b"<table>" + b"<tr>" * 300000, "limit")


def test_too_many_rows_or_lines():
    rows = [["01/04/2025", "Tea", "10", "", str(5000 - n)] for n in range(LIMIT + 1)]
    for data in (table([HEAD, *rows]), xlsx([HEAD, *rows]), xlsx([HEAD, *rows[:200]], [HEAD, *rows[200:]])):
        refused(data, "limit")
    assert len(file_rows(table([HEAD, *rows[:LIMIT]]))) == LIMIT
    refused(table([["x", "y", "z"]] * 5001), "limit")


def test_odd_files_do_not_take_long():
    texts = ["-" * 2000, "@" * 2000, "a" * 2000, "upi " * 500, "((" * 1000, "Total " * 300]
    begun = time.monotonic()
    for text in texts:
        prepare(file_rows(table([HEAD, *([["02/04/2025", text, "10", "", ""]] * 300)])), date(2025, 5, 1))
        try:
            file_rows(table([HEAD, *([[text, text, "", "", ""]] * 1000)]))
        except Problem:
            pass
    for text in (b"<table>" + b"<" * 900000, b"<table><tr><td>" + b"<!--" * 200000, b"<table><tr><td>" + b"a" * 900000 + b"<b"):
        refused(text, "format")
    assert time.monotonic() - begun < 20


def test_the_name_of_a_part_is_never_followed():
    data = xlsx([HEAD, ROW], extra={"../../evil.xml": "<x/>", "xl/worksheets/../../../evil.xml": "<x/>"})
    assert only(data) == SWIGGY


def test_lines_that_are_no_payments():
    rows = [["", "Opening Balance", "", "", "1340.50"], ROW, ["", "/more words", "", "", ""], ["Total", "", "340.50", "", ""],
            ["", "GRAND TOTAL", "340.50", "0", ""], ["", "", "340.50", "", ""], ["1,340.50", "1", "340.50", "0", "1,000.00"], ["****", "****", "****", "****", "****"],
            ["This statement needs no signature and was made by a computer on 01/05/2025.", "", "", "", ""]]
    assert only(table([HEAD, *rows])) == SWIGGY
    kept = file_rows(table([HEAD, ["03/04/2025", "TOTAL", "500", "", ""], ["31/02/25", "Tea", "10", "", ""], ["", "Milk", "10", "", ""],
                            ["04/04/2025", "Bread", "", "", ""]]))
    assert [r["item"] for r in kept] == ["TOTAL", "Tea", "Milk", "Bread"]
    rows, warning = prepare(kept, date(2025, 5, 1))
    assert warning and [r["check"] for r in rows] == [False, True, True, True]


def sheet(body):
    return xlsx([], extra={"xl/worksheets/sheet1.xml": MAIN.format("worksheet", f"<sheetData>{body}</sheetData>"),
                           "xl/sharedStrings.xml": MAIN.format("sst", "<si><t>" + "ab " * 900000 + "</t></si>")})


@pytest.mark.parametrize("data", [
    sheet(('<row>' + '<c t="s"><v>0</v></c>' * 128 + '</row>') * 1000), sheet("<row>" * 3000 + '<c r="A1"><v>1</v></c>' * 20000 + "</row>" * 3000),
    b"<table><tr><td>" + b"a<b>" * 150000, b"," * 4000000,
    xlsx([HEAD], extra={"xl/styles.xml": MAIN.format("styleSheet", f'<numFmts><numFmt numFmtId="1" formatCode="{"[" * 100000}"/></numFmts>')})],
    ids=["one long text everywhere", "rows in rows", "text in pieces", "only commas", "a long format"])
def test_small_files_that_ask_for_much_work(data):
    begun = time.process_time()  # our own work, not how busy the computer is
    with pytest.raises(Problem):
        file_rows(data)
    assert time.process_time() - begun < 2
