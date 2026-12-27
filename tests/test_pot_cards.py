from datetime import timedelta

from app.rules import today_india
from tests.calls import join, write
from tests.test_chat import page
from tests.test_pot_talk import confirmed, proposal
from tests.test_pots import URL, add, data, move, undo


def test_turn_snapshots_survive_edits_deletion_and_undo(make):
    fake = confirmed(proposal("create", name="Trip", target=1000),
                     proposal("put", name="Trip", amount=210),
                     proposal("take", name="Trip", amount=50),
                     proposal("edit", name="Trip", rename="Goa", target=1500),
                     proposal("remove", name="Goa"))
    c = make(fake)
    join(c, "en-IN")
    for i, text in enumerate(["Save 1000 for Trip", "Put 210 into Trip", "Take 50 from Trip",
                              "Rename Trip to Goa and change target to 1500", "Remove Goa goal", "yes"]):
        data(write(c, text, str(i)))
    removed, asked, edited, take, put, created = page(c)["turns"]
    assert removed["status"] == "undo" and asked["status"] is None
    assert {t["status"] for t in (created, put, take, edited)} == {"changed"}
    assert created["pot"]["before"] is None and created["pot"]["after"]["target"] == 1000
    assert put["pot"]["before"]["saved"] == 0 and put["pot"]["after"]["saved"] == 210
    assert take["pot"]["before"] == put["pot"]["after"] and take["pot"]["after"]["saved"] == 160
    assert edited["pot"]["before"]["name"] == "Trip" and edited["pot"]["after"]["name"] == "Goa"
    assert removed["pot"]["after"] is None and removed["pot"]["before"] == edited["pot"]["after"]
    assert removed["pot"]["before"]["target"] == 1500
    for turn in (removed, edited, take, put, created):
        data(undo(c, turn["batch_id"]))
        restored = next(t for t in page(c)["turns"] if t["id"] == turn["id"])
        assert restored["status"] == "undone" and restored["pot"] == turn["pot"]


def test_priority_undo_checks_both_goals_and_keeps_the_card(make, store):
    c = make(confirmed(proposal("first", name="Phone")))
    join(c, "en-IN")
    trip = f"{URL}/{add(c)}"
    data(c.post(trip + "/first", json={"request_id": "pin"}))
    add(c, "Phone", saved=20, request="phone")
    data(write(c, "Put Phone first"))
    turn, = page(c)["turns"]
    assert turn["status"] == "undo" and turn["pot"]["after"]["first"]
    moved = data(move(c, trip, 90))["batch_id"]
    assert page(c)["turns"][0]["status"] == "changed"
    data(undo(c, moved))
    assert page(c)["turns"][0]["status"] == "undo"
    store.daily_key(today_india() + timedelta(days=3))
    expired, = page(c)["turns"]
    assert expired["status"] == "expired" and expired["pot"] == turn["pot"]


def test_deletion_conflicts_with_a_new_priority(make):
    c = make(confirmed(proposal("remove", name="Phone")))
    join(c, "en-IN")
    number = add(c, "Phone")
    data(c.post(f"{URL}/{number}/first", json={"request_id": "pin"}))
    data(write(c, "Remove Phone goal"))
    other = add(c, "Laptop", request="l")
    data(c.post(f"{URL}/{other}/first", json={"request_id": "pin2"}))
    assert page(c)["turns"][0]["status"] == "changed"
