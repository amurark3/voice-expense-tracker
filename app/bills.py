"""Reduce untrusted extraction output to an editable draft. Money is integer paise."""
import re
from datetime import date

from app.rules import CATEGORIES, OTHER, MAX_ITEM, InvalidAction, paise_of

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


def printed_date(raw):
    """Return the printed date and whether we had to interpret a local format."""
    if isinstance(raw, str):
        try:
            local = DAY_FIRST.fullmatch(raw)
            if local:
                year = int(local[4]) + (2000 if len(local[4]) == 2 else 0)
                return date(year, int(local[3]), int(local[1])), True
            if re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", raw):
                return date.fromisoformat(raw), False
        except ValueError:
            pass
    return None, False


def _adjustment(value, kind):
    if type(value) not in (int, float, str):
        return None
    raw = str(value).strip()
    sign = -1 if kind == "discount" else 1
    if raw.startswith("-") and kind in ("round_off", "discount"):
        sign, raw = -1, raw[1:]
    if re.fullmatch(r"0(?:\.0{1,2})?", raw):
        return 0
    amount = _amount(raw)
    return sign * amount if amount else None


def _extras(fields):
    taxes = fields.get("taxes", [])
    if not isinstance(taxes, list):
        taxes = [taxes]
    values = [_adjustment(value, "taxes") for value in taxes[:50]]
    for key in ("service", "delivery", "tip", "round_off", "discount"):
        if key in fields:
            values.append(_adjustment(fields[key], key))
    return sum(filter(None, values)), any(values), None in values or len(taxes) > 50


def suggestion(value):
    return value if isinstance(value, str) and value in CATEGORIES else OTHER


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


def review(fields, annotations, today, *, partial=False):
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
    day, local = printed_date(fields.get("date"))
    if not day or local or day > today:
        check.add("date")
    day = day or today
    category = suggestion(fields.get("category"))
    if "category" in fields and (category != fields["category"] or not _sure(notes, "category")):
        check.add("category")
    rows = fields.get("items", [])
    items = _items(rows, notes.get("items"))
    extras, present, incomplete = _extras(fields)
    incomplete = (incomplete or bool(fields.get("incomplete")) or not isinstance(rows, list)
                  or len(items) != len(rows) or any(row["amount"] is None for row in items))
    if partial:
        check.update(("shop", "date", "total", "category"))
        incomplete = True
        for item in items:
            item["check"] = True
    return dict(shop=shop, date=day.isoformat(), today=today.isoformat(), total=total, check=sorted(check),
                items=items, extras=extras, has_extras=present, incomplete=incomplete,
                suggested=category, category=category)
