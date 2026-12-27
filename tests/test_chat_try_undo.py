from datetime import timedelta

import pytest

from app.recording import handle
from tests.calls import join
from tests.conversation_cases import NOW, contract
from tests.fakes import FakeSarvam
from tests.test_chat import page


def test_undo_a_limit_then_the_try_in_this_book_only(store, make, monkeypatch):
    monkeypatch.setattr("app.guard.arrival", lambda: NOW + timedelta(seconds=30))
    from tests.conversation_cases import prepare, TALKS
    c, stranger = make(), make()
    join(c, "en-IN")
    join(stranger, "en-IN")
    owner = store.visitor(c.cookies["expenses"]).list_id
    from app.rules import Action
    entries = [Action("add", None, "tea", 5000, "chai_snacks", NOW.date()-timedelta(n)) for n in range(23)]
    store.apply(owner, entries, "seed")
    for i, text in enumerate(("60000 for a phone", "where can I save?", "I'll try it", "actually make it two")):
        handle(store, FakeSarvam(), owner, text, "en-IN", str(i), NOW+timedelta(seconds=i))
    changed, started, *_ = page(c)["turns"]
    assert changed["try"]["limit"] == 2 and changed["try_undo"]
    def undo(client, turn):
        return client.post(f"/api/chat/{turn['id']}/undo-try").status_code
    assert undo(stranger, changed) == 404
    assert undo(c, started) == 409
    assert undo(c, changed) == undo(c, changed) == 200
    assert page(c)["turns"][0]["status"] == "undone"
    assert store.week_data(owner, NOW.date()-timedelta(99), NOW.date())[2][0]["limit"] == 5
    assert undo(c, started) == 200
    assert not store.week_data(owner, NOW.date()-timedelta(99), NOW.date())[2]
    assert len(store.entries(owner, NOW.date()-timedelta(28))) == 23
