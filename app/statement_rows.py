"""Reduce bank and wallet exports to editable, identifier-free rows in integer paise."""
import csv
import hashlib
import io
import re
import unicodedata
from collections import Counter
from datetime import datetime

from app.bills import printed_date
from app.rules import MAX_ITEM, MAX_RUPEES

LIMIT = 300
HEADINGS = {
    "date": "date|transactiondate|txndate|trandate|transactiondatetime|datetime|dateandtime|postingdate|txndatetime",
    "item": "narration|description|transactionremarks|particulars|details|transactiondetails|remarks|merchant|"
            "merchantname|payee|paidto|paidby|paidtofrom|transactiondescription|name|title|transactionparticulars",
    "debit": "dr|debit|debitamount|withdrawal|withdrawals|withdrawalamount|withdrawalamt|debitamt|moneyout|paidout",
    "credit": "cr|credit|creditamount|deposit|deposits|depositamount|depositamt|creditamt|moneyin|paidin",
    "amount": "amount|transactionamount|txnamount|value|amountrs|amountdrcr",
    "kind": "type|transactiontype|drcr|crdr|debitcredit|creditdebit|txntype|drcrflag|drc",
    "status": "status|transactionstatus|txnstatus",
    "balance": "balance|closingbalance|runningbalance|availablebalance|balanceaftertransaction",
    "ref": "refno|referenceno|chequerefno|chqrefno|transactionid|upitransactionid|utr|utrno|referencenumber",
}
REASONS = {
    "failed": r"failed|failure|unsuccessful|pending|declined|cancelled|rejected|reversal|reversed|rev|rvsl|return",
    "refund": r"refund(?:ed)?|cashback|chargeback",
    "self": r"self|own (?:a c|ac|account|transfer)|between accounts",
    "card": r"(?:credit card|cc|creditcard|card) (?:bill|payment|pmt|pay|autopay)|ccbill|ccpayment|cred club",
    "cash": r"atm|atw|nwd|cash (?:wdl|withdrawal|withdraw|w d)|cashwdl",
}
NUMBER = re.compile(r"([+-]?)\s*(\d{1,13}|\d{1,2}(?:,\d{2}){0,4},\d{3}|\d{1,3}(?:,\d{3}){1,3})"
                    r"(?:\.(\d{1,2}))?\s*(dr|cr|debit|credit|[+-])?\.?", re.I | re.ASCII)


class Problem(ValueError):
    """A localizable refusal, never an excerpt."""


def _columns(fields):
    columns = {}
    for i, field in enumerate(fields):
        key = re.sub("[^a-z]", "", field.lower())
        key = re.sub("(inr|rs|rupees)$", "", key) if key != "particulars" else key
        for name, choices in HEADINGS.items():
            if key in choices.split("|"):
                columns.setdefault(name, i)
                if key == "paidto":
                    columns["out"] = i
    return columns if {"date", "item"} <= columns.keys() and columns.keys() & {"amount", "debit", "credit"} else {}


def _read(text, delimiter):
    columns, result = {}, []
    for fields in csv.reader(io.StringIO(text, newline=""), delimiter=delimiter, skipinitialspace=True, strict=True):
        if len(fields) > 128:
            raise Problem("format")
        if not fields or not any(s.strip() for s in fields):
            continue
        header = _columns(fields) if not columns or not any(c.isdigit() for c in "".join(fields)) else {}
        if header:
            columns, width = header, len(fields)
            continue
        if not columns or len(fields) == 1:
            continue
        raw = {k: fields[i].strip() if i < len(fields) else "" for k, i in columns.items()}
        if not raw["date"] and not any(raw.get(k) for k in ("amount", "credit", "debit")):
            continue
        if len(result) == LIMIT:
            raise Problem("limit")
        if any(len(v) > 2048 for v in raw.values()):
            raise Problem("format")
        if len(fields) != width:
            raw["check"] = True
        result.append(raw)
    return result


def csv_rows(data):
    try:
        text = data.decode("utf-16" if data.startswith((b"\xff\xfe", b"\xfe\xff")) else "utf-8-sig")
        if "\0" in text:
            raise Problem("format")
        for delimiter in sorted(",\t;|", key=text[:8192].count, reverse=True):
            try:
                rows = _read(text, delimiter)
            except csv.Error:
                continue
            if rows:
                return rows
    except UnicodeError:
        pass
    raise Problem("format")


def _day(raw):
    value = re.split(r"[T ,]+\d{1,2}:\d{2}", raw.strip(" '"))[0].replace(".", "/")
    day, _ = printed_date(value)
    if day:
        return day
    value = re.sub(r"[-/, ]+", " ", value).strip()
    for fmt in ("%d %b %Y", "%d %b %y", "%d %B %Y", "%b %d %Y", "%B %d %Y"):
        try:
            return datetime.strptime(value, fmt).date()
        except ValueError:
            pass


def _sign(text):
    value = text.lower().strip(". ")
    if value in ("-", "dr", "debit", "debited", "d", "paid", "sent", "payment", "outgoing", "withdrawal"):
        return -1
    if value in ("+", "cr", "credit", "credited", "c", "received", "incoming", "deposit"):
        return 1
    return 0


def _money(value):
    value = re.sub(r"^(?:₹|inr|rs\.?)", "", value.strip(" '"), flags=re.I).strip()
    if value.startswith("(") and value.endswith(")"):
        value = "-" + value[1:-1]
    match = NUMBER.fullmatch(value)
    if not match:
        return None, 0
    signs = {_sign(s) for s in (match[1], match[4]) if s}
    if len(signs) > 1:
        return None, 0
    return int(match[2].replace(",", ""))*100 + int((match[3] or "").ljust(2, "0")), next(iter(signs), 0)


def merchant(text):
    text = unicodedata.normalize("NFKC", text)
    text = re.sub(r"[^/|:;\s]*@[^/|:;\s]*", " ", text.replace("-", "/"))
    text = re.sub(r"\b(?:to transfer|by transfer|paid to|received from|payment to|sent to)\b", "", text, flags=re.I)
    for part in re.split(r"[/|:;*#<>]", text):
        words = []
        for word in part.split():
            if re.search(r"[\d@]", word) or re.fullmatch(r"x+|upi|dr|cr|pos|imps|neft|rtgs|p2[am]|"
                                                         r"ref|utr|txn|transfer|vpa|inr|purchase|payment|to|by",
                                                         word, re.I):
                continue
            clean = "".join(c for c in word if unicodedata.category(c)[0] in "LM")
            if clean and len(clean) <= 30:
                words.append(clean.capitalize() if clean.isupper() or clean.islower() else clean)
        if words:
            return " ".join(words[:5])[:MAX_ITEM].strip()
    return ""


def _transaction(raw, today):
    day = _day(raw.get("date", ""))
    bad = bool(raw.get("check")) or not day or day > today
    signals = {_sign(raw.get("kind", ""))}
    text = raw.get("item", "")
    if raw.get("out") or re.search(r"\b(paid to|sent to|upi[/ -]dr)\b", text, re.I):
        signals.add(-1)
    if re.search(r"\b(received from|upi[/ -]cr)\b", text, re.I):
        signals.add(1)
    amounts = []
    for field, direction in (("debit", -1), ("credit", 1), ("amount", 0)):
        value = raw.get(field, "")
        if value in ("", "-", "--"):
            continue
        amount, sign = _money(value)
        if amount is None:
            bad = True
        elif amount:
            amounts.append(amount)
            signals.update((direction, sign))
    signals.discard(0)
    amount = amounts[0] if len(set(amounts)) == 1 and amounts[0] <= MAX_RUPEES * 100 else None
    balance, polarity = _money(raw.get("balance", ""))
    if balance is not None:
        balance *= polarity or 1
    elif raw.get("balance"):
        bad = True
    info = " ".join(raw.get(k, "") for k in ("item", "kind", "status"))
    info = re.sub("[^a-z]+", " ", info.lower())
    reason = next((k for k, pattern in REASONS.items() if re.search(r"\b(" + pattern + r")\b", info)), "")
    return dict(date=day.isoformat() if day else "", amount=amount, item=merchant(text), reason=reason,
                sign=next(iter(signals), 0), balance=balance, ref=raw.get("ref", ""),
                check=bad or not amount or len(signals) > 1 or len(amounts) > 1)


def _deltas(rows):
    previous = None
    for row in rows:
        balance = row["balance"]
        if balance is not None and previous is not None:
            yield row, balance - previous
        previous = balance


def _order(rows):
    days = [r["date"] for r in rows if r["date"]]
    if days and days[0] != days[-1]:
        return rows if days[0] < days[-1] else rows[::-1]

    def matches(order):
        return sum(abs(delta) == row["amount"] for row, delta in _deltas(order))
    return max((rows, rows[::-1]), key=matches)


def prepare(records, today):
    if not records or len(records) > LIMIT:
        raise Problem("limit" if records else "format")
    rows = [_transaction(record, today) for record in records]
    warning = any(r["check"] for r in rows)
    for row, delta in _deltas(_order(rows)):
        direction = 1 if delta > 0 else -1
        if abs(delta) != row["amount"] or row["sign"] not in (0, direction):
            row["check"] = warning = True
        elif not row["sign"]:
            row["sign"] = direction
    occurrences = Counter()
    for row in rows:
        sign, balance, ref = row.pop("sign"), row.pop("balance"), row.pop("ref")
        row["reason"] = row["reason"] or ("incoming" if sign > 0 else "")
        row["check"] |= not sign or not row["item"]
        base = (row["date"], row["amount"], ref or (row["item"].casefold(), balance))
        occurrences[base] += 1
        ordinal = 1 if ref or balance is not None else occurrences[base]
        row["source"] = hashlib.sha256(repr((base, ordinal)).encode()).hexdigest()
    return rows, warning
