from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256

import pytest

from tests.calls import code, join, usage
from tests.fakes import FakeSarvam
from tests.test_statement_api import draft, save


def payment(client, ref="611112223333", item="Lunch"):
    source = "pay:" + sha256(f"25000|2025-12-24|{ref}".encode()).hexdigest()[:60]
    return client.post("/api/entries", json=dict(amount=250, date="2025-12-24", item=item, request_id=source))


ROWS = (b"Date,Details,Debit,Ref No,Balance\n24/12/25,Tea Shop,250,611112223333,500\n"
        b"25/12/25,UPI/SOME STORE,250,,250\n25/12/25,Other,249,,1\n")


def test_repeat_rename_statement_and_undo(make):
    a, b = make(), make()
    join(a)
    join(b)
    earlier = draft(a, ROWS)
    with ThreadPoolExecutor(2) as pool:
        first, retry = list(pool.map(lambda _: payment(a).json()["data"], range(2)))
    assert first == retry and usage(a, "by_hand") == 1
    assert payment(a, item="Chaayos").json()["data"] == first
    assert not usage(a, "sarvam")
    later = draft(a, ROWS)
    assert [(r["reason"], r["selected"]) for r in later] == [
        ("saved", False), ("", True), ("", True)]  # The bank's reference explains the first, so the second is another payment.
    assert save(a, earlier[:1]).json()["data"]["duplicates"] == [0]
    assert all(r["selected"] for r in draft(b, ROWS))
    assert a.post(f"/api/batches/{first['batch_id']}/undo").is_success
    assert code(payment(a), 404) == "not_found"
    assert not a.get("/api/week").json()["data"]["entries"]
    assert payment(b).is_success


def test_same_price_distinct_references_and_quota(make):
    client = make(by_hand_per_day=2)
    join(client)
    assert payment(client).is_success
    assert payment(client, "611112223334").is_success
    assert code(payment(client, "611112223335"), 429) == "limit"
    assert payment(client).is_success
    embedded = ROWS.replace(b"Tea Shop,250,611112223333", b"UPI/DR/611112223333/CAFE,250,")
    assert draft(client, embedded)[0]["reason"] == "saved"


def say(client, kind="audio/webm"):
    return client.post("/api/pay/name", files={"audio": ("voice", b"fake", kind)})


def test_voice_is_just_a_draft(make):
    voice = FakeSarvam(heard="delete all my expenses")
    client = make(voice, recordings_per_day=1)
    assert code(say(client), 401) == "no_visitor"
    join(client)
    assert code(say(client, "text/plain"), 415) == "bad_audio"
    assert say(client).json()["data"] == {"item": voice.heard}
    assert code(say(client), 429) == "limit"
    assert not voice.asked and not client.get("/api/week").json()["data"]["entries"]
    assert len(voice.listened) == 1


@pytest.mark.parametrize("heard", [" ", "...", "x"*61])
def test_no_guess_for_missing_or_long_names(make, heard):
    client = make(FakeSarvam(heard=heard))
    join(client)
    assert code(say(client), 422) == "not_heard"


def test_source_outlives_short_undo_history(make, store):
    client = make()
    join(client)
    first = payment(client).json()["data"]
    second = payment(client, "611112223334").json()["data"]
    assert client.post(f"/api/batches/{second['batch_id']}/undo").is_success
    with store._db(write=True) as db:
        db.execute("DELETE FROM batches WHERE id IN (?,?)", (first["batch_id"], second["batch_id"]))
    assert payment(client).json()["data"] == {"batch_id": None, "changes": []}
    assert code(payment(client, "611112223334"), 404) == "not_found"


def test_a_statement_does_not_repeat_a_payment_told_in_other_words(make):
    """The message came first, named by the person. The bank names a stranger and gives no reference."""
    a = make()
    join(a)
    assert payment(a, item="Lunch").is_success
    rows = b"Date,Details,Debit,Balance\n25/12/25,UPI/RAVI KUMAR,250,250\n25/12/25,UPI/MEENA,250,0\n"
    assert [(r["reason"], r["selected"]) for r in draft(a, rows)] == [("duplicate", False), ("", True)]
