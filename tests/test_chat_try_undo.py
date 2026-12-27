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


@pytest.mark.parametrize("words", ["stop the try", "I have had enough of this one"])
def test_a_try_ended_by_words_can_be_taken_up_again(words, store, make, monkeypatch):
    from app.rules import Action
    from tests.test_conversation_doubt import Prism
    monkeypatch.setattr("app.guard.arrival", lambda: NOW + timedelta(seconds=30))
    c = make()
    join(c, "en-IN")
    owner, day = store.visitor(c.cookies["expenses"]).list_id, NOW.date()
    store.apply(owner, [Action("add", None, "tea", 5000, "chai_snacks", day-timedelta(n)) for n in range(23)], "seed")
    for i, text in enumerate(("60000 for a phone", "where can I save?", "I'll try it", words)):
        handle(store, Prism("read_stop"), owner, text, "en-IN", str(i), NOW+timedelta(seconds=i))

    def attempt():
        return store.week_data(owner, day-timedelta(99), day)[2][0]
    stopped, started, *_ = page(c)["turns"]
    assert attempt()["answer"] == "stopped" and stopped["try_undo"] and not started["try_undo"]
    for _ in range(2):
        assert c.post(f"/api/chat/{stopped['id']}/undo-try").status_code == 200
    assert not attempt()["answer"] and page(c)["turns"][0]["status"] == "undone" and page(c)["turns"][1]["try_undo"]


def test_prism_ends_a_try_only_while_it_is_talked_about(store):
    from app.rules import Action
    from tests.test_conversation_doubt import Prism
    owner, day = store.create_visitor("en-IN")[1], NOW.date()
    store.apply(owner, [Action("add", None, "tea", 5000, "chai_snacks", day-timedelta(n)) for n in range(23)], "seed")
    chat = Prism("read_stop")
    chat.replies = ['{"status": "chat"}'] * 3
    for i, text in enumerate(("where can I save?", "60000 for a phone", "where can I save?", "I'll try it",
                              "60000 for a trip", "I want to stop smoking")):
        handle(store, chat, owner, text, "en-IN", str(i), NOW+timedelta(seconds=i))
    assert not store.week_data(owner, day-timedelta(99), day)[2][0]["answer"]
