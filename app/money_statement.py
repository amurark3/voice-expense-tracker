"""Only deterministic rules for cash flow. Leave ambiguous credits for review."""
import re
from datetime import date
from hashlib import sha256

from app.statement_rows import _day, _money, merchant

KINDS = {
    "salary": "salary|sal credit|payroll|wages?|pension",
    "business": "business|freelance|invoice|client payment|sales?|merchant settlement|professional fees",
    "interest": "interest|int pd|int paid|int cr|int credit|sb int",
    "gift": "gift|shagun",
    "other": "income|dividend|rent received|rental|bonus|stipend",
}
FIELDS = {"card name": "card", "credit card": "card", "statement date": "date", "bill date": "date",
          "total amount due": "amount", "total due": "amount", "payment due date": "due", "due date": "due"}


def metadata(fields, info):
    label, _, inline = fields[0].strip().partition(":")
    key = " ".join(label.lower().split())
    if key in ("credit card statement", "card statement"):
        info["credit_card"] = True
        return True
    if key in FIELDS:
        info[FIELDS[key]] = (inline or next((s for s in fields[1:] if s.strip()), "")).strip()[:128]
        return True


def nickname(text):
    bank = re.search(r"\b(hdfc|sbi|icici|axis|kotak|amex|hsbc|idfc)(?:cc|card)?\b", text, re.I)
    suffix = re.search(r"(?:[x*]{2,}|ending (?:in )?)\s*(\d{4})\b", text, re.I)
    # CRED and BillDesk identify a collection service, not the card being paid.
    clean = re.sub(r"\b(?:credit\s*card|card|cc|bill|autopay|ending|payment|pmt|pay|cred|club|billdesk)\b",
                   " ", text, flags=re.I)
    name = merchant(clean)
    if bank and (suffix or bank[1].casefold() not in name.casefold()):
        name = bank[1].upper()
    if not bank and not suffix and re.search(r"\b(?:cred|billdesk|ccpay|ccpayment|ccbill)\b", text, re.I):
        return ""
    return (name[:53] + (" •" + suffix[1] if suffix else "")).strip()


def bill_info(info):
    if not (info.get("credit_card") or "card" in info or ("amount" in info and "due" in info)):
        return None
    def day(field):
        value = _day(str(info.get(field, "")))
        return value.isoformat() if value else None
    amount, sign = _money(str(info.get("amount", "")))
    return dict(card=nickname(str(info.get("card", ""))), amount=amount if sign >= 0 else None,
                date=day("date"), due=day("due"))


def classify(row, raw, bill):
    text = raw.get("item", "")
    info = re.sub("[^a-z]+", " ", text.lower())
    incoming = row.pop("credit")
    flow = "expense"
    if bill:
        if incoming or re.search(r"\b(payment received|payment thank you|payment credited)\b", info):
            flow = "skip"
            row["reason"] = "received" if row["reason"] in ("", "card", "incoming") else row["reason"]
        else:
            flow = "purchase"
            row["reason"] = "" if row["reason"] == "card" else row["reason"]
        row["source"] = sha256((bill["card"].casefold() + row["source"]).encode()).hexdigest()
    elif incoming:
        flow = "income"
        if re.search(r"\b(loan|disbursal|disbursement|disbursed|borrowing|borrowed)\b", info):
            row["reason"] = "loan"
        if re.search(r"\b(payment received|card payment|credit card)\b", info) and row["reason"] == "card":
            row["reason"] = "received"
        kind = next((k for k, words in KINDS.items() if re.search(r"\b(" + words + r")\b", info)), None)
        if kind and row["reason"] == "incoming":
            row["reason"] = ""
        row["kind"] = kind or "other"
    elif row["reason"] == "card":
        flow = "payment"
        row["card"] = nickname(text)
    row["flow"] = flow
    if flow != "expense":
        row["source"] = flow + ":" + row["source"]


def decorate(rows, known):
    for row in rows:
        flow = row["flow"]
        if flow == "payment":
            card = known.get(row["card"], {})
            row.update(in_book=card.get("in_book"), category=card.get("category"))
        row["selected"] = not row["check"] and (not row["reason"] or flow == "payment" and row["reason"] == "card")


def _next(day, days):
    number = date.fromisoformat(day).toordinal() + days
    return date.fromordinal(min(max(number, 1), date.max.toordinal())).isoformat()


def known_money(db, owner, rows):
    sources = [r["source"] for r in rows if r.get("flow") in ("income", "payment")]
    if not sources:
        return set(), set()
    days = [r["date"] for r in rows if r["date"]]
    start, end = (_next(min(days), -1), _next(max(days), 1)) if days else ("0001-01-01", "0001-01-01")
    existing, near = set(), set()
    for table, name, amount in (("income", "item", "amount_paise"), ("card_payments", "card", "amount")):
        records = db.execute(f"SELECT source,day,{name},{amount} FROM {table} WHERE list_id=? AND"
                             f" (day BETWEEN ? AND ? OR source IN ({','.join('?' * len(sources))}))",
                             (owner, start, end, *sources)).fetchall()
        for source, day, item, value in records:
            existing.add(source)
            near.add((table, day, item.casefold(), value))
            if source and source.startswith("pay:"):
                # A message names a payer or card in another way than a statement, and can come a day apart.
                near.update((table, _next(day, days), None, value) for days in (-1, 0, 1))
    return existing - {None}, near
