"""Reduce bank and wallet exports to editable, identifier-free rows in integer paise."""
import hashlib
import re
from collections import Counter
from datetime import datetime

from app.bills import printed_date
from app.rules import MAX_RUPEES
from app.statement_names import AFTER, merchant

LIMIT = 300
TITLES = frozenset("mr mrs ms miss shri smt dr".split())
REASONS = {
    "failed": r"failed|failure|unsuccessful|pending|initiated|declined|cancelled|rejected|reversal|reversed|revert|reversalof|rev|rvsl|"
              r"returned|(?:chq|cheque|ach|nach|ecs|neft|imps) (?:return|rtn)|upi rtn",
    "refund": r"refund(?:ed)?|cashback|chargeback",
    "self": r"(?:add|load) money|money (?:added|loaded)|wallet (?:load|top ?up|recharge|add)|(?:load|top ?up|add|recharge) (?:[a-z]+ ){0,2}wallet|"
            r"lite (?:load|top ?up)|balance (?:re)?load|(?:trf|tfr|transfer) (?:to|from) (?:sb|savings?)|fd opening|"
            r"self(?! (?:service|care|drive|help|made))|own (?:a c|ac|account|transfer)|between accounts|(?:auto )?sweep(?: (?:in|out|trf|transfer))?|"
            r"(?:trf|tfr|transfer) (?:to|from) (?:fd|rd)|(?:fd|rd) (?:booked|booking|creation|closure|through|instal[a-z]*)|(?:fixed|recurring) deposit",
    "card": r"(?:credit card|cc|creditcard|(?<!debit )card) (?:bill|payment|pmt|pay|autopay)|ccbill|ccpayment|ccpay|cred club|cardpayment|billdesk cc|"
            r"billpay dr [a-z]*cc|cc x* ?autopay|upi cred|(?:sbi|hdfc|icici|axis|kotak)card|(?:to|dr) [a-z]+ credit card",
    "cash": r"atm(?! (?:card|amc|annual|charge|charges|chg|chrg|fee|decl))|atw|nwd|eaw|atl|(?:cash|csh) (?:wdl?|wdr|withdrawal|withdraw|w d)|cwdr|cashwdl|cashwithdrawal",
}
# Words for a card's own bill. In a line about something bought with a card they say nothing.
CARD_BILL = re.compile(r"\b(?:credit\s*cards?|onecard|sbi\s?cards?|amex|american\s?express|"
                       r"(?:hdfc|icici|axis|kotak|rbl|hsbc|idfc|indusind)\s+(?:bank\s+)?cards?)\b", re.I)
CARD_USED = re.compile(r"\b(?:debit|purchase|pos|ecom|fees?|charges?|chgs?|chrgs?|annual|amc|paid (?:via|using|with|from))\b", re.I)
NUMBER = re.compile(r"([+-]?)\s*(\d{1,13}|\d{1,2}(?:,\d{2}){0,4},\d{3}|\d{1,3}(?:,\d{3}){1,3})"
                    r"(?:\.(\d{1,2}))?\s*(dr|cr|debit|credit|[+-])?\.?", re.I | re.ASCII)


class Problem(ValueError):
    """A localizable refusal, never an excerpt."""


def _day(raw):
    value = re.split(r"[T ,]+\d{1,2}:\d{2}", " ".join(raw.split()).strip(" '"))[0].replace(".", "/")
    value = re.sub(r"^(?:mon|tue|wed|thu|fri|sat|sun)[a-z]*[, ]+|(?<=\d)(?:st|nd|rd|th)\b", "", value, flags=re.I)
    value = re.sub(r"^(\d{4})/(\d\d?)/(\d\d?)$", lambda m: f"{m[1]}-{m[2]:0>2}-{m[3]:0>2}", value)
    day, _ = printed_date(value)
    if day:
        return day
    value = re.sub(r"\bsept\b", "sep", re.sub(r"[-/, ]+", " ", value).strip(), flags=re.I)
    for fmt in ("%d %b %Y", "%d%b%Y", "%d %b %y", "%d %B %Y", "%b %d %Y", "%B %d %Y"):
        try:
            return datetime.strptime(value, fmt).date()
        except ValueError:
            pass


def _sign(text):
    value = text.lower().strip(". ")
    if value in ("-", "dr", "debit", "debited", "d", "paid", "sent", "money sent", "paid to", "payment", "outgoing", "withdrawal"):
        return -1
    if value in ("+", "cr", "credit", "credited", "c", "received", "money received", "received from", "incoming", "deposit"):
        return 1
    return 0


def _money(value):
    value = re.sub(r"[\u2212\u2013]", "-", value)
    value = re.sub(r"\s*\(\s*(dr|cr)\s*\)$", r" \1", value, flags=re.I)
    value = re.sub(r"^([+-]?)\s*(?:₹|inr|rs\.?)", r"\1", value.strip(" '"), flags=re.I).strip()
    if value.startswith("(") and value.endswith(")"):
        value = "-" + value[1:-1]
    match = NUMBER.fullmatch(value)
    if not match:
        return None, 0
    signs = {_sign(s) for s in (match[1], match[4]) if s}
    if len(signs) > 1:
        return None, 0
    return int(match[2].replace(",", ""))*100 + int((match[3] or "").ljust(2, "0")), next(iter(signs), 0)


def _own(name, holder):
    """The same full name on both sides, as banks shorten it. A single word could be anybody."""
    one, other = ([w for w in text.casefold().split() if w not in TITLES] for text in (name, holder))
    if len(one) < 2 or len(other) < 2:
        return False
    cut = " ".join(one)
    return (one[0], one[-1]) == (other[0], other[-1]) or len(cut) >= 8 and " ".join(other).startswith(cut)


def _pays_card(text):
    text = AFTER.sub("", text)
    # CRED pays card bills
    return bool(re.search(r"(?:^|[-/])CRED(?: CLUB)?\s*(?:[-/]|$)", text, re.I) or CARD_BILL.search(text) and not CARD_USED.search(text))


def _transaction(raw, today, holder=""):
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
    name = merchant(text)
    if not reason and _pays_card(text):
        reason = "card"
    if not reason and _own(name, holder):
        reason = "self"
    status = raw.get("status", "").strip().lower()
    if status in ("processing", "in progress"):
        reason = "failed"
    if status and not reason and status not in ("success", "successful", "completed", "paid", "settled", "done"):
        bad = True
    return dict(date=day.isoformat() if day else "", amount=amount, item=name, reason=reason,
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
        return sum(abs(delta) == row["amount"] and (not row["sign"] or row["sign"] * delta > 0)
                   for row, delta in _deltas(order))
    return max((rows, rows[::-1]), key=matches)


def _odd_signs(records, rows):
    """A withdrawal of -100 among others without a minus is money that came back, or it is not."""
    for field in ("debit", "credit"):
        minus = [_money(record.get(field, ""))[1] < 0 and bool(re.match(r"\W*[-\u2212\u2013(]", record[field])) for record in records]
        if len({m for m, record in zip(minus, records) if _money(record.get(field, ""))[0]}) > 1:
            for row, odd in zip(rows, minus):
                row["check"] |= odd


def prepare(records, today):
    if not records or len(records) > LIMIT:
        raise Problem("limit" if records else "format")
    holder = merchant(re.split(r"[,(/]|\b[sdw]/o\b", records[0].get("holder", ""), flags=re.I)[0])
    rows = [_transaction(record, today, holder) for record in records]
    _odd_signs(records, rows)
    warning = any(r["check"] for r in rows)
    for row, delta in _deltas(_order(rows)):
        direction = 1 if delta > 0 else -1
        if abs(delta) != row["amount"] or row["sign"] not in (0, direction):
            row["check"] = warning = True
        elif not row["sign"]:
            row["sign"] = direction
    # A reversal can appear as a separate credit after an apparently successful debit.
    reversed_refs = {(r["ref"], r["amount"]) for r in rows if r["reason"] == "failed" and r["sign"] > 0
                     and r["ref"].strip("0 -")}
    occurrences = Counter()
    for row in rows:
        sign, balance, ref = row.pop("sign"), row.pop("balance"), row.pop("ref")
        if (ref, row["amount"]) in reversed_refs:
            row["reason"] = "failed"
        row["credit"] = sign > 0
        row["reason"] = row["reason"] or ("incoming" if sign > 0 else "")
        row["check"] |= not sign or not row["item"]
        ref = ref if re.search("[1-9]", ref) else ""  # NA and UPI tell no payments apart
        identity = balance if balance is not None else ref or row["item"].casefold()
        base = (row["date"], row["amount"], sign, identity)
        occurrences[base] += 1
        ordinal = 1 if ref or balance is not None else occurrences[base]
        row["source"] = hashlib.sha256(repr((base, ordinal)).encode()).hexdigest()
        if ordinal < occurrences[base]:
            row["reason"] = row["reason"] or "duplicate"  # the same line again, of which only one can be saved
    return rows, warning
