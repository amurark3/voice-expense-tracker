"""Reduce untrusted extraction output to an editable draft. Money is integer paise."""
import re
from datetime import date

from app.rules import MAX_ITEM, InvalidAction, paise_of

MONEY = re.compile(
    r"(?:₹|Rs\.?)?\s*([0-9]{1,7}|[0-9]{1,2}(?:,[0-9]{2}){0,2},[0-9]{3}|[0-9]{1,3},[0-9]{3})"
    r"(?:(\.[0-9]{1,2})|/-)?", re.I)
DAY_FIRST = re.compile(r"([0-9]{1,2})([/-])([0-9]{1,2})\2([0-9]{2}|[0-9]{4})")


def _object(value):
    return value if isinstance(value, dict) else {}


def _name(value):
    if not isinstance(value, str):
        return ""
    safe = re.sub(r"[\x00-\x1f\x7f-\x9f\ud800-\udfff\u202a-\u202e\u2066-\u2069]", " ", value[:256])
    return " ".join(safe.split())[:MAX_ITEM].strip()


def _amount(value):
    if type(value) not in (int, float, str):
        return None
    printed = MONEY.fullmatch(str(value).strip())
    if not printed:
        return None
    try:
        return paise_of(printed[1].replace(",", "") + (printed[2] or ""))
    except InvalidAction:
        return None


def _sure(notes, key):
    score = _object(notes.get(key)).get("confidence")
    return type(score) in (float, int) and .85 <= score <= 1


def _items(rows, notes):
    if not isinstance(rows, list):
        return []
    result = []
    for index, row in enumerate(rows[:50]):
        row = _object(row)
        note = _object(notes[index]) if isinstance(notes, list) and index < len(notes) else {}
        name, amount = _name(row.get("name")), _amount(row.get("amount"))
        if name or amount:
            check = not (name and amount and _sure(note, "name") and _sure(note, "amount") and name == row.get("name"))
            result.append(dict(name=name, amount=amount, check=check))
    return result


def review(fields, annotations, today):
    fields, notes = _object(fields), _object(annotations)
    kind, payment = fields.get("kind"), _name(fields.get("payment")).casefold()
    if payment == "pending":
        return {"reason": "bill_pending"}
    if payment == "failed":
        return {"reason": "bill_declined"}
    if kind == "upi" and (payment != "paid" or not _sure(notes, "payment")):
        return {"reason": "bill_unpaid"}
    if kind not in ("receipt", "upi"):
        return {"reason": "bill_other"}
    total = _amount(fields.get("total"))
    if total is None:
        return {"reason": "bill_missing"}
    shop = _name(fields.get("shop"))
    check = {key for key in ("shop", "date", "total") if not _sure(notes, key)}
    if not shop or isinstance(fields.get("shop"), str) and len(fields["shop"]) > MAX_ITEM:
        check.add("shop")
    raw = fields.get("date")
    try:
        local = DAY_FIRST.fullmatch(raw) if isinstance(raw, str) else None
        if local:
            check.add("date")
            year = int(local[4]) + (2000 if len(local[4]) == 2 else 0)
            day = date(year, int(local[3]), int(local[1]))
        else:
            day = date.fromisoformat(raw if isinstance(raw, str) and len(raw) == 10 else "")
    except ValueError:
        day = today
        check.add("date")
    if day > today:
        check.add("date")
    return dict(shop=shop, date=day.isoformat(), today=today.isoformat(), total=total, check=sorted(check),
                items=_items(fields.get("items"), notes.get("items")))
