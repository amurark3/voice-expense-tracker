"""Books that got payments from bank messages in an earlier version. A statement must not bring them in again."""
from hashlib import sha256

from tests.calls import join
from tests.test_statement_api import draft

ROWS = (b"Date,Details,Debit,Ref No,Balance\n24/12/25,Tea Shop,250,611112223333,500\n"
        b"25/12/25,UPI/SOME STORE,250,,250\n25/12/25,Other,249,,1\n")


def mark(ref="611112223333"):
    return "pay:" + sha256(f"25000|2025-12-24|{ref}".encode()).hexdigest()[:60]


def paid(client, store, item="Lunch"):
    """An expense with the mark that the earlier version kept."""
    saved = client.post("/api/entries", json=dict(amount=250, date="2025-12-24", item=item, request_id="old")).json()["data"]
    number = saved["changes"][0]["after"]["id"]
    with store._db(write=True) as db:
        [owner] = db.execute("SELECT list_id FROM entries WHERE id=?", (number,)).fetchone()
        db.execute("INSERT INTO statement_sources(entry_id,list_id,source) VALUES (?,?,?)", (number, owner, mark()))
    return owner


def test_a_statement_knows_the_payment_by_its_reference(make, store):
    client, other = make(), make()
    join(client)
    join(other)
    paid(client, store)
    assert [(r["reason"], r["selected"]) for r in draft(client, ROWS)] == [("saved", False), ("", True), ("", True)]
    assert all(r["selected"] for r in draft(other, ROWS))
    embedded = ROWS.replace(b"Tea Shop,250,611112223333", b"UPI/DR/611112223333/CAFE,250,")
    assert draft(client, embedded)[0]["reason"] == "saved"


def test_a_statement_knows_the_payment_told_in_other_words(make, store):
    client = make()
    join(client)
    paid(client, store)
    rows = b"Date,Details,Debit,Balance\n25/12/25,UPI/RAVI KUMAR,250,250\n25/12/25,UPI/MEENA,250,0\n"
    assert [(r["reason"], r["selected"]) for r in draft(client, rows)] == [("duplicate", False), ("", True)]


def test_a_statement_does_not_bring_back_what_a_refund_took_off(make, store):
    client = make()
    join(client)
    owner = paid(client, store, "Tea Shop")
    with store._db(write=True) as db:
        db.execute("INSERT INTO pay_returns(list_id,source,batch,item,amount,day) VALUES (?,?,?,?,?,?)",
                   (owner, "pay:refund", 1, "Some Store", 25000, "2025-12-25"))
    assert [r["reason"] for r in draft(client, ROWS)] == ["saved", "duplicate", ""]


def test_nothing_of_the_automation_is_left(make):
    client = make()
    join(client)
    for path in ("/api/pay/book", "/sw.js", "/static/bahi-khata-payments.shortcut", "/static/paylink.js"):
        assert client.get(path).status_code == 404, path
    for path in ("/api/pay/name", "/api/pay/several", "/api/pay/refund", "/shared"):
        assert client.post(path).status_code in (404, 405), path
