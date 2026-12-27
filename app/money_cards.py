"""Project the same dated payments onto bills regardless of file arrival order."""
from datetime import date

from app.entries import UndoConflict
from app.rules import Action, InvalidAction


def card_name(value):
    name = " ".join((value or "").split())
    if not name:
        raise InvalidAction("card")
    return name


def cards(db, owner, today):
    found = {}
    for card, answer, category in db.execute(
            "SELECT card,in_book,category FROM card_choices WHERE list_id=? ORDER BY batch", (owner,)).fetchall():
        found[card] = dict(card=card, in_book=None if answer is None else bool(answer),
                           category=category, unmatched=[], bills=[])
    # A later card statement can supply purchases for a bill first entered by hand.
    bills = {}
    for row in db.execute("SELECT card,day,amount,due,purchases FROM card_bills WHERE list_id=? ORDER BY day,batch",
                          (owner,)).fetchall():
        card, day, amount, due, purchases = row
        bills[card, day] = dict(date=day, amount=amount, due=due, purchases=bool(purchases), payments=[],
                               left=amount, extra=0, overdue=False)
    for (card, _), bill in bills.items():
        found[card]["bills"].append(bill)
    for card, day, amount, number in db.execute(
            "SELECT card,day,amount,id FROM card_payments WHERE list_id=? ORDER BY day,id", (owner,)).fetchall():
        _assign(found[card], dict(id=number, date=day, amount=amount))
    for card in found.values():
        for bill in card["bills"]:
            bill["overdue"] = bool(bill["left"] and bill["due"] and bill["due"] < today.isoformat())
    return found


def _assign(card, payment):
    eligible = [b for b in card["bills"] if b["date"] <= payment["date"]]
    if not eligible:
        card["unmatched"].append(payment)
        return
    bill = next((b for b in eligible if b["left"]), eligible[-1])
    bill["payments"].append(payment)
    bill["extra"] += max(0, payment["amount"] - bill["left"])
    bill["left"] = max(0, bill["left"] - payment["amount"])


def choose(card, answer, category, allowed):
    if answer is None:
        if card["in_book"] is None:
            raise InvalidAction("answer")
        return
    if not answer and category not in allowed:
        raise InvalidAction("category")
    card.update(in_book=answer, category=None if answer else category)


def add_bill(db, owner, batch, card, bill, purchases):
    old = next((b for b in card["bills"] if b["date"] == bill.date), None)
    if old:
        if old["amount"] != bill.amount or (old["due"] and bill.due and old["due"] != bill.due):
            raise InvalidAction("bill")
        if (old["purchases"] or not purchases) and (old["due"] or not bill.due):
            return False
    db.execute("INSERT INTO card_bills(list_id,card,batch,amount,day,due,purchases) VALUES (?,?,?,?,?,?,?)",
               (owner, card["card"], batch, bill.amount, bill.date, bill.due or (old and old["due"]),
                int(purchases or bool(old and old["purchases"]))))
    return True


def _payments(card):
    for payment in card["unmatched"]:
        yield payment, False
    for bill in card["bills"]:
        for payment in bill["payments"]:
            yield payment, bill["purchases"]


def projection(card):
    return {p["id"]: card["category"] if not covered and card["in_book"] is False else None
            for p, covered in _payments(card)}


def reconcile(db, caller, batch, names):
    """Only change expenses generated here. Keep links across deletion so ordinary undo restores them."""
    owner = caller.list_id
    existing = {r[0]: tuple(r)[1:] for r in db.execute(
        "SELECT l.payment,e.id,e.item,e.day,e.amount_paise,e.category FROM card_entries l"
        " JOIN entries e ON e.id=l.entry_id AND e.list_id=l.list_id WHERE l.list_id=?", (owner,)).fetchall()}
    changes = []
    current = cards(db, owner, caller.today)
    for name in names:
        card = current[name]
        for p, covered in _payments(card):
            prior = existing.get(p["id"])
            wanted = not covered and card["in_book"] is False
            # A new payment is no reason to overwrite someone's edit or re-add their deletion.
            before = names[name]["before"].get(p["id"])
            if before == (card["category"] if wanted else None):
                continue
            if before and not prior:
                continue
            if prior and tuple(prior[1:]) != (name, p["date"], p["amount"], before):
                raise UndoConflict
            if wanted and not prior:
                action = Action("add", None, name, p["amount"], card["category"], date.fromisoformat(p["date"]))
            elif prior and not wanted:
                action = Action("delete", prior[0], None, None, None, None)
            elif prior and prior[4] != card["category"]:
                action = Action("change", prior[0], None, None, card["category"], None)
            else:
                continue
            change = caller.store._apply_one(db, owner, action, batch)
            changes.append(change)
            if not prior:
                db.execute("INSERT INTO card_entries(list_id,payment,entry_id,batch) VALUES (?,?,?,?)",
                           (owner, p["id"], change.after.id, batch))
    return changes
