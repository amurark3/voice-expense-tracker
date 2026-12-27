"""Tables from the files banks export, whatever their name says: Excel, old Excel, HTML and plain text.

Everything stays in memory. Cells are only ever text: no formula is worked out and no link or entity is followed."""
import csv
import io
import os
import re
import zipfile
from datetime import datetime, timedelta
from html.parser import HTMLParser
from xml.etree import ElementTree

import xlrd

from app.statement_dates import arranged
from app.statement_grid import MAX_COLUMNS, MAX_LINES, read_grid
from app.statement_rows import Problem

PART = 8 * 1024 * 1024  # one unpacked part of a workbook
WHOLE = 16 * 1024 * 1024
HTML = 1024 * 1024
LONG = 2100  # more than any cell of a payment may hold
SHEETS = 10
OLE = b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1"
MADE_FOR_DATES = {*range(14, 18), 22, *range(27, 37), *range(50, 59)}


def _number(value):
    """12 digits of a reference stay as they are, and 120.05000000000001 becomes 120.05 again."""
    whole = round(value)
    if abs(value - whole) < 1e-6:
        return str(whole)
    return f"{value:.2f}" if abs(value - round(value, 2)) < 1e-6 else repr(value)


def _date(serial, from_1904):
    if not 1 <= serial < 100000:
        return _number(serial)
    start = datetime(1904, 1, 1) if from_1904 else datetime(1899, 12, 30)
    return (start + timedelta(days=int(serial))).date().isoformat()


class Workbook:
    """The parts of an .xlsx file that hold text and numbers."""

    def __init__(self, data):
        self.left = WHOLE
        self.zip = zipfile.ZipFile(io.BytesIO(data))
        if len(self.zip.infolist()) > 500:
            raise Problem("format")
        if any(part.flag_bits & 1 for part in self.zip.infolist()):
            raise Problem("locked")

    def part(self, name):
        try:
            with self.zip.open(name) as file:  # The size a part claims to have may be wrong.
                data = file.read(min(PART, self.left) + 1)
        except KeyError:
            return None
        self.left -= len(data)
        if len(data) > PART or self.left < 0:
            raise Problem("limit")
        text = data.decode("utf-8-sig")
        if re.search(r"<!(?:DOCTYPE|ENTITY)", text, re.I):
            raise Problem("format")
        # Without the names of the namespaces, which differ between writers.
        root = ElementTree.fromstring(text)
        for node in root.iter():
            node.tag = node.tag.rpartition("}")[2]
        return root

    def dated(self):
        """The cell styles that show a number as a date."""
        styles = self.part("xl/styles.xml")
        if styles is None:
            return set()
        own = {f.get("numFmtId"): re.sub(r'"[^"]*"|\[[^]]*\]|\\.', "", f.get("formatCode", "")[:255]).lower()
               for f in styles.iter("numFmt")}
        formats = [x.get("numFmtId", "0") for group in styles.iter("cellXfs") for x in group.iter("xf")]
        return {i for i, f in enumerate(formats)
                if (re.search("[dy]", own[f]) if f in own else f.isdigit() and int(f) in MADE_FOR_DATES)}

    def sheets(self):
        shared = self.part("xl/sharedStrings.xml")
        self.strings = [_text(node) for node in shared.findall("si")] if shared is not None else []
        book = self.part("xl/workbook.xml")
        settings = next(book.iter("workbookPr"), None) if book is not None else None
        self.from_1904 = settings is not None and settings.get("date1904") in ("1", "true")
        self.dates = self.dated()
        hidden = self.hidden(book)
        names = [n for n in self.zip.namelist() if re.fullmatch(r"xl/worksheets/[^/]+\.xml", n) and n not in hidden]
        for name in sorted(names, key=lambda n: (len(n), n))[:SHEETS]:
            yield [self.row(node) for node in _limited(self.part(name).findall("sheetData/row"))]

    def hidden(self, book):
        """Sheets the person never saw may repeat or hold other payments."""
        links = self.part("xl/_rels/workbook.xml.rels")
        if book is None or links is None:
            return set()
        places = {link.get("Id"): "xl/" + link.get("Target", "").removeprefix("/").removeprefix("xl/") for link in links}
        return {places.get(next((v for k, v in sheet.attrib.items() if k.endswith("}id")), ""))
                for sheet in book.iter("sheet") if sheet.get("state") in ("hidden", "veryHidden")}

    def row(self, node):
        cells = []
        for cell in node.findall("c"):
            letters = re.match("[A-Z]{1,3}", cell.get("r", ""))
            place = _place(letters[0]) if letters else len(cells)
            if place >= MAX_COLUMNS:
                break
            cells += [""] * (place + 1 - len(cells))
            cells[place] = self.cell(cell)
        return cells

    def cell(self, node):
        kind, value = node.get("t", "n"), node.findtext("v") or ""
        if kind == "inlineStr":
            return _text(node)
        if kind == "s":
            return self.strings[int(value)] if value.isdigit() and int(value) < len(self.strings) else ""
        if kind != "n" or not value:
            return value
        number = float(value)
        style = node.get("s", "0")
        return _date(number, self.from_1904) if style.isdigit() and int(style) in self.dates else _number(number)


def _text(node):
    spoken = {id(t) for guide in node.iter("rPh") for t in guide.iter("t")}  # how to read Japanese, not the text itself
    return "".join(t.text or "" for t in node.iter("t") if id(t) not in spoken)[:LONG]


def _place(letters):
    number = 0
    for letter in letters:
        number = number * 26 + ord(letter) - 64
    return number - 1


def _limited(rows):
    for count, row in enumerate(rows):
        if count >= MAX_LINES:
            raise Problem("limit")
        yield row


def _old_cell(cell, datemode):
    if cell.ctype == xlrd.XL_CELL_DATE:
        return _date(cell.value, datemode == 1)
    if cell.ctype == xlrd.XL_CELL_NUMBER:
        return _number(cell.value)
    return cell.value if cell.ctype == xlrd.XL_CELL_TEXT else ""


def _old_sheets(data):
    if "EncryptedPackage".encode("utf-16-le") in data:
        raise Problem("locked")
    try:
        with open(os.devnull, "w") as nowhere:  # It would print what it finds odd in a file.
            book = xlrd.open_workbook(file_contents=data, logfile=nowhere, on_demand=True, ragged_rows=True)
            for index in range(min(book.nsheets, SHEETS)):
                sheet = book.sheet_by_index(index)
                if sheet.visibility:
                    continue
                yield [[_old_cell(cell, book.datemode) for cell in sheet.row(n)[:MAX_COLUMNS]]
                       for n in _limited(range(sheet.nrows))]
    except xlrd.XLRDError as error:
        raise Problem("locked" if "encrypt" in str(error).lower() else "format") from None


class _Tables(HTMLParser):
    """Rows of <table>, and of the XML that old Excel wrote."""
    ROW, CELL = ("tr", "row"), ("td", "th", "cell")

    def __init__(self):
        super().__init__()
        self.rows, self.cell, self.hidden = [], None, False

    def handle_starttag(self, tag, attrs):
        if tag in self.ROW:
            self.finish()
            self.rows.append([])
        elif tag in self.CELL and self.rows:
            self.finish()
            place = dict(attrs).get("ss:index") or ""
            if place.isdigit() and int(place) <= MAX_COLUMNS:
                self.rows[-1] += [""] * (int(place) - 1 - len(self.rows[-1]))
            self.cell = []
            self.rows[-1].append("")
        elif tag == "br" and self.cell is not None:
            self.cell.append(" ")
        elif tag in ("script", "style"):
            self.hidden = True

    def handle_endtag(self, tag):
        if tag in self.CELL + self.ROW:
            self.finish()
        elif tag in ("script", "style"):
            self.hidden = False

    def handle_data(self, data):
        if self.cell is not None and not self.hidden:
            self.cell.append(data)

    def finish(self):
        if self.cell is not None:
            self.rows[-1][-1] = " ".join("".join(self.cell).split())
        self.cell = None

    def close(self):
        super().close()
        self.finish()


def _html(text):
    if len(text) > HTML:
        raise Problem("limit")
    tables = _Tables()
    tables.feed(text)
    tables.close()
    return tables.rows


def _decoded(data):
    if data.startswith((b"\xff\xfe", b"\xfe\xff")):
        return data.decode("utf-16")
    # Without a mark, every second byte of plain letters is zero.
    start = data[:400]
    for zeros, encoding in ((start[1::2], "utf-16-le"), (start[::2], "utf-16-be")):
        if len(start) > 8 and zeros.count(0) > len(zeros) * .8:
            return data.decode(encoding)
    try:
        return data.decode("utf-8-sig")
    except UnicodeDecodeError:
        return data.decode("cp1252", "replace")


def _table(text, delimiter):
    """Banks also leave single quotation marks in their text, which are then no quoting."""
    lines = io.StringIO(text, newline="")
    try:
        return list(_limited(csv.reader(lines, delimiter=delimiter, skipinitialspace=True, strict=True)))
    except csv.Error:
        return [line.split(delimiter) for line in _limited(text.splitlines())]


def _text_rows(data):
    text = _decoded(data)
    if "\0" in text:
        raise Problem("format")
    if re.match(r"\s*<", text) and re.search(r"<(?:table|(?:\w+:)?workbook)\b", text[:100000], re.I):
        return read_grid(_html(re.sub(r"(</?)ss:", r"\1", text)))
    for delimiter in sorted(",\t;|", key=text[:8192].count, reverse=True):
        if rows := read_grid(_table(text, delimiter)):
            return rows
    return []


def file_rows(data):
    """The transactions of any file but a PDF."""
    try:
        if data.startswith(b"PK\x03\x04"):
            rows = arranged(map(read_grid, Workbook(data).sheets()))
        elif data.startswith(OLE):
            rows = arranged(map(read_grid, _old_sheets(data)))
        else:
            rows = arranged([_text_rows(data)])
    except Problem:
        raise
    except Exception:  # A broken file fails in many ways. What it said is private.
        raise Problem("format") from None
    if not rows:
        raise Problem("format")
    return rows
