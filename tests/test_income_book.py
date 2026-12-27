from datetime import date

import pytest

from app.income_book import prepare
from app.store import UndoConflict
from tests.test_money import BANK, guest, manual, month, read, save, undo  # noqa: F401

DAY = date(2025, 4, 1)


def change(store, owner, request, operation, **values):
    with store._change(owner) as db:
        plan, reason = prepare(db, owner, DAY, dict(op=operation, kind="salary", **values))
        if not plan:
            return reason
        return store._apply(db, owner, [], request, income=plan)[0]


def test_import_edit_remove_undo_and_source(store, guest):
    owner = store.visitor(guest.cookies["expenses"]).list_id
    imported = save(guest, "file", BANK)
    assert change(store, owner, "wrong", "change", old=501, amount=300) == "which"
    changed = change(store, owner, "edit", "change", old=100009, amount=500)
    assert month(guest)["money"]["receipts"][0]["amount"] == 500
    assert read(guest, BANK)["rows"][0]["reason"] == "saved"
    with pytest.raises(UndoConflict):
        store.undo(owner, imported["batch_id"])
    assert month(guest)["total"] == 50.11
    removed = change(store, owner, "remove", "delete", old=500)
    assert not month(guest)["money"]["receipts"]
    with pytest.raises(UndoConflict):
        store.undo(owner, changed)
    store.undo(owner, removed)
    store.undo(owner, changed)
    assert month(guest)["money"]["receipts"][0]["amount"] == 100009
    undo(guest, imported)
    assert not month(guest)["money"]["months"]


def test_same_duplicate_rule_as_manual_and_no_guessing(store, guest):
    owner = store.visitor(guest.cookies["expenses"]).list_id
    other = store.create_visitor("en-IN")[1]
    values = dict(item="Salary", amount=500, date=str(DAY))
    manual(guest, "m", flow="income", kind="salary", **values)
    assert change(store, owner, "dup", "add", **values) == "duplicate"
    assert change(store, other, "no", "delete", old=500) == "which"
    assert change(store, other, "yes", "add", **values)
    new = change(store, owner, "new", "add", **dict(values, amount=400))
    assert change(store, owner, "bad", "delete") == "which"
    assert change(store, owner, "dup2", "change", old=400, amount=500) == "duplicate"
    store.undo(owner, new)
    assert len(month(guest)["money"]["receipts"]) == 1
