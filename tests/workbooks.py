"""Writes small Excel files, new and old, with only Python."""
import io
import struct
import zipfile
from datetime import date
from xml.sax.saxutils import escape

STYLES = ('<styleSheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"><numFmts count="1">'
          '<numFmt numFmtId="164" formatCode="dd\\-mmm\\-yyyy"/></numFmts><cellXfs count="3"><xf numFmtId="0"/>'
          '<xf numFmtId="14"/><xf numFmtId="164"/></cellXfs></styleSheet>')
MAIN = '<{0} xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">{1}</{0}>'


def letters(place):
    return (chr(64 + place // 26) if place >= 26 else "") + chr(65 + place % 26)


def _cell(value, where, strings):
    if value in ("", None):
        return ""
    if isinstance(value, date):
        return f'<c r="{where}" s="2"><v>{(value - date(1899, 12, 30)).days}</v></c>'
    if isinstance(value, (int, float)):
        return f'<c r="{where}"><v>{value!r}</v></c>'
    if strings is None:
        return f'<c r="{where}" t="inlineStr"><is><t>{escape(value)}</t></is></c>'
    strings.append(value)
    return f'<c r="{where}" t="s"><v>{len(strings) - 1}</v></c>'


def xlsx(*sheets, shared=True, extra=None):
    strings, parts = [] if shared else None, {}
    for number, rows in enumerate(sheets, 1):
        body = "".join(f'<row r="{r}">' + "".join(_cell(v, f"{letters(c)}{r}", strings) for c, v in enumerate(row)) + "</row>"
                       for r, row in enumerate(rows, 1))
        parts[f"xl/worksheets/sheet{number}.xml"] = MAIN.format("worksheet", f"<sheetData>{body}</sheetData>")
    parts["xl/workbook.xml"] = MAIN.format("workbook", "<sheets/>")
    parts["xl/styles.xml"] = STYLES
    if shared:
        parts["xl/sharedStrings.xml"] = MAIN.format("sst", "".join(f"<si><t>{escape(s)}</t></si>" for s in strings))
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as file:
        for name, text in {**parts, **(extra or {})}.items():
            file.writestr(name, text)
    return out.getvalue()


def ole(streams):
    """The container of old Office files: whole sectors only, one FAT sector, one or two directory sectors."""
    fat, body, entries = [0xFFFFFFFD], b"", []
    for name, data in streams.items():
        data = data.ljust(4096, b"\0")
        data += b"\0" * (-len(data) % 512)
        first, count = len(fat), len(data) // 512
        fat += [*range(first + 1, first + count), 0xFFFFFFFE]
        body += data
        entries.append((name, 2, first, len(data)))
    folder = len(fat)
    fat.append(0xFFFFFFFE)
    entries.insert(0, ("Root Entry", 5, 0xFFFFFFFE, 0))
    directory = b""
    for n, (name, kind, first, size) in enumerate(entries):
        text = name.encode("utf-16-le")
        after = n + 1 if 0 < n < len(entries) - 1 else 0xFFFFFFFF
        directory += (text.ljust(64, b"\0") + struct.pack("<HBBIII", len(text) + 2, kind, 1, 0xFFFFFFFF, after,
                      1 if n == 0 else 0xFFFFFFFF) + b"\0" * 36 + struct.pack("<IQ", first, size))
    header = (b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1" + b"\0" * 16 + struct.pack("<HHHHH", 0x3E, 3, 0xFFFE, 9, 6) + b"\0" * 6
              + struct.pack("<IIIIIIIII", 0, 1, folder, 0, 4096, 0xFFFFFFFE, 0, 0xFFFFFFFE, 0) + struct.pack("<I", 0)
              + b"\xff" * (108 * 4))
    table = struct.pack(f"<{len(fat)}I", *fat).ljust(512, b"\xff")
    assert len(table) == 512 and len(directory) <= 512
    return header + table + body + directory.ljust(512, b"\0")


def _record(number, data):
    return struct.pack("<HH", number, len(data)) + data


def xls(rows, locked=False):
    """A real old workbook (Excel 95), as xlrd reads it."""
    def start(kind):
        return _record(0x0809, struct.pack("<HHHH", 0x0500, kind, 0x096C, 1993))
    cells = b""
    for r, row in enumerate(rows):
        for c, value in enumerate(row):
            if isinstance(value, (int, float)):
                cells += _record(0x0203, struct.pack("<HHHd", r, c, 0, value))
            elif value:
                text = value.encode("cp1252")
                cells += _record(0x0204, struct.pack("<HHHH", r, c, 0, len(text)) + text)
    before = start(5) + (_record(0x2F, b"\x01\x02\x03\x04") if locked else b"") + _record(0x42, struct.pack("<H", 1252))
    end = _record(0x0A, b"")
    name = _record(0x85, struct.pack("<IBBB", len(before) + 17 + len(end), 0, 0, 6) + b"Sheet1")
    return ole({"Book": before + name + end + start(0x10) + cells + end})
