"""Reduce bank and wallet exports to editable, identifier-free rows in integer paise."""
import hashlib
import re
from collections import Counter
from datetime import datetime

from app.bills import printed_date
from app.rules import MAX_RUPEES
from app.statement_names import merchant

LIMIT = 300
REASONS = {
    "failed": r"failed|failure|unsuccessful|pending|initiated|declined|cancelled|rejected|reversal|reversed|revert|reversalof|rev|rvsl|"
              r"returned|(?:chq|cheque|ach|nach|ecs|neft|imps) (?:return|rtn)|upi rtn",
    "refund": r"refund(?:ed)?|cashback|chargeback",
    "self": r"self(?! (?:service|care|drive|help|made))|own (?:a c|ac|account|transfer)|between accounts|(?:auto )?sweep(?: (?:in|out|trf|transfer))?|"
            r"(?:trf|tfr|transfer) (?:to|from) (?:fd|rd)|(?:fd|rd) (?:booked|booking|creation|closure|through|instal[a-z]*)|(?:fixed|recurring) deposit",
    "card": r"(?:credit card|cc|creditcard|(?<!debit )card) (?:bill|payment|pmt|pay|autopay)|ccbill|ccpayment|ccpay|cred club|cardpayment|billdesk cc|"
            r"billpay dr [a-z]*cc|cc x* ?autopay|upi cred|(?:sbi|hdfc|icici|axis|kotak)card|(?:to|dr) [a-z]+ credit card",
    "cash": r"atm(?! (?:card|amc|annual|charge|charges|chg|chrg|fee|decl))|atw|nwd|eaw|atl|cash (?:wdl|withdrawal|withdraw|w d)|cashwdl|cashwithdrawal",
}
NUMBER = re.compile(r"([+-]?)\s*(\d{1,13}|\d{1,2}(?:,\d{2}){0,4},\d{3}|\d{1,3}(?:,\d{3}){1,3})"
                    r"(?:\.(\d{1,2}))?\s*(dr|cr|debit|credit|[+-])?\.?", re.I | re.ASCII)


class Problem(ValueError):
    """A localizable refusal, never an excerpt."""


def _day(raw):
    value = re.split(r"[T ,]+\d{1,2}:\d{2}", " ".join(raw.split()).strip(" '"))[0].replace(".", "/")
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
    """The same full name on both sides. A single word could be anybody."""
    words = re.sub(r"\b(?:mr|mrs|ms|shri|smt|dr)\b", " ", holder.casefold()).split()
    return len(words) > 1 and name.casefold().split() == words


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
    if not reason and re.search(r"(?:^|[-/])CRED(?: CLUB)?\s*(?:[-/]|$)", text, re.I):
        reason = "card"  # CRED pays card bills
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


def prepare(records, today):
    if not records or len(records) > LIMIT:
        raise Problem("limit" if records else "format")
    holder = merchant(records[0].get("holder", ""))
    rows = [_transaction(record, today, holder) for record in records]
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
        ref = ref if ref.strip("0 -") else ""
        identity = balance if balance is not None else ref or row["item"].casefold()
        base = (row["date"], row["amount"], sign, identity)
        occurrences[base] += 1
        ordinal = 1 if ref or balance is not None else occurrences[base]
        row["source"] = hashlib.sha256(repr((base, ordinal)).encode()).hexdigest()
    return rows, warning
