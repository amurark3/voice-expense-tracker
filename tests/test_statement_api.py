import json
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from types import SimpleNamespace

import pytest

from app.goals import GoalChange
from app.rules import today_india
from tests.calls import code, join, usage
from tests.test_bill_reader import Documents

PATH = "/api/statements"
PDF = b"%PDF-1.4\n1 0 obj <</Type/Page>> endobj\n%%EOF"
CSV = b"Date,Details,Amount\n02/01/25,UPI-SWIGGY-id@ybl-123,-42.10\n03/01/25,Rani,-10\n"


class Statement(Documents):
    def extract(self, *, file, schema, instructions, request_options, **options):
        self.called("extract", request_options)
        assert file[0][0] == "statement.pdf" and file[0][2] == "application/pdf"
        assert "rows" in json.loads(schema)["properties"] and "instructions" in instructions
        assert options["mode"] == "basic" and options["auto_orient"]
        return SimpleNamespace(job_id="remote-id")


def start(client, raw=CSV):
    return client.post(PATH, content=raw)


def save(client, rows, request="one"):
    return client.post(PATH + "/save", json=dict(request_id=request, rows=rows))


def draft(client, raw=CSV):
    return start(client, raw).json()["data"]["rows"]


def test_private_poll_cancel_expiry_categories(make, monkeypatch):
    from app import bill_jobs
    now = 1000
    monkeypatch.setattr(bill_jobs, "clock", lambda: now)
    rows = [dict(date="01/04/25", item=name, debit="87.50") for name in
            ["Swiggy", "UPI-RANI-rani@bank-567", "Rani", "Uber"]]
    sure = {k: {"confidence": .95} for k in rows[0]}
    fake = Statement("running", rows=rows, annotations={"rows": [sure]*3 + [{}]})
    fake.replies = ['{"categories":["health"]}']
    client, other = make(fake), make(fake)
    assert code(start(client), 401) == "no_visitor"
    join(client)
    join(other)
    saved = draft(client)[0]
    assert saved["category"] == "eating_out"
    assert save(client, [dict(saved, category="fuel", chosen=True)]).is_success
    handle = start(client, PDF).json()["data"]["job"]
    path = PATH + "/" + handle
    assert other.post(path).status_code == other.delete(path).status_code == 404
    assert not client.post("/api/bills/" + handle).is_success
    for _ in range(2):
        assert client.post(path).json()["data"]["waiting"]
    assert fake.calls == ["extract", "status"]
    now += 4
    result = client.post(path)
    assert "rani@" not in result.text and "567-" not in result.text
    rows = result.json()["data"]["rows"]
    assert [r["category"] for r in rows] == ["fuel", "health", "health", "local_travel"]
    assert not rows[0]["check"] and rows[-1]["check"]
    [messages] = fake.asked
    assert json.loads(messages[-1]["content"]) == ["Rani"]
    assert usage(client, "sarvam") == 5
    assert client.delete(path).is_success and client.post(path).status_code == 404
    path = PATH + "/" + start(other, PDF).json()["data"]["job"]
    now += 1000
    assert other.post(path).status_code == 404


def test_limits_before_calls(make):
    fake = Statement()
    client = make(fake)
    join(client)
    assert code(start(client, PDF.replace(b"endobj", b"/Encrypt 2 0 R")), 422) == "statement_locked"
    assert code(start(client, PDF.replace(b"/Page", b"/Pages /Count 11")), 422) == "statement_limit"
    assert code(start(client, b"%PDF-garbage"), 422) == "statement_format"
    assert start(client, bytes(5*1024*1024+1)).status_code == 413
    large = PDF.replace(b"endobj", b" "*2**21)
    assert client.post("/api/bills", content=large).status_code == 413
    assert start(client, large).is_success and start(client).is_success
    assert code(start(client), 429) == "limit" and fake.calls == ["extract"]


def test_meter_and_partial(make):
    for cap in range(4):
        fake = Statement("partially_completed", rows=[dict(item="Swiggy", date="1/2/25", debit="12")])
        client = make(fake, sarvam_calls_per_day=cap*(cap+1)//2)
        join(client)
        reply = start(client, PDF)
        if cap:
            reply = client.post(PATH + "/" + reply.json()["data"]["job"])
        if cap < 3:
            assert code(reply, 429) == "limit"
        else:
            data = reply.json()["data"]
            assert data["warning"] and data["rows"][0]["check"]


def test_csv_no_model_retry_overlap_and_undo(make):
    fake = Statement()
    client = make(fake)
    join(client)
    rows = draft(client)
    assert not fake.asked and not fake.calls and not client.get("/api/week").json()["data"]["entries"]
    rows[0]["item"] = "Dinner"
    with ThreadPoolExecutor(2) as pool:
        first, again = [r.json()["data"] for r in pool.map(lambda _: save(client, rows), range(2))]
    assert first == again and len(first["changes"]) == 2 and usage(client, "by_hand") == 1
    assert first["tip"] == {"item": "Dinner", "count": 1, "amount": 4210}
    overlap = draft(client, CSV + b"04/01/25,Uber,-87\n")
    assert [r["reason"] for r in overlap] == ["saved", "saved", ""]
    assert not save(client, rows, "second").json()["data"]["changes"]
    assert len(save(client, overlap, "third").json()["data"]["changes"]) == 1
    assert client.post(f"/api/batches/{first['batch_id']}/undo").is_success
    assert save(client, rows).status_code == 404
    assert len(save(client, rows, "fresh").json()["data"]["changes"]) == 2


def test_duplicate_and_manual_quota(make):
    client = make(by_hand_per_day=2)
    join(client)
    rows = draft(client)
    client.post("/api/entries", json=dict(item="Swiggy Foods", amount=42.1, date="2025-01-01", request_id="x"))
    assert draft(client)[0]["reason"] == "duplicate"
    assert save(client, rows).json()["data"]["duplicates"] == [0]
    assert save(client, [dict(rows[0], confirmed=True)]).is_success
    assert code(save(client, rows[1:], "more"), 429) == "limit"


def test_invalid_and_goal(make, store):
    client = make()
    join(client)
    today = today_india()
    owner = store.visitor(client.cookies["expenses"])[0]
    rows = draft(client)
    for bad in [dict(amount=True), dict(amount=1.5), dict(amount=-2), dict(category="bogus"),
                dict(date="2025-02-29"), dict(item=" "), dict(source="fake")]:
        assert code(save(client, [rows[0], dict(rows[1], **bad)]), 422) == "invalid"
    assert save(client, rows*151).status_code == 422 and not usage(client, "by_hand")
    store.apply(owner, [], "goal", GoalChange(today, saving=5000, money=100000))
    rows[0]["date"] = (today - timedelta(days=1)).isoformat()
    rows[1]["date"] = today.isoformat()
    result = save(client, rows).json()["data"]
    goal, spent = store.goal(owner)
    assert goal.first == today and result["changes"][0]["after"]["id"] > goal.after_entry
    assert spent == {today: 1000}


def test_recover_poll_without_repeating_category_call(make, monkeypatch):
    from app import bill_jobs
    now = 1000
    monkeypatch.setattr(bill_jobs, "clock", lambda: now)
    fake = Statement(rows=[dict(date="1/2/25", item="Cafe", debit="2")])
    fake.replies = ["malformed"]
    client = make(fake)
    join(client)
    path = PATH + "/" + start(client, PDF).json()["data"]["job"]
    for _ in range(2):
        assert client.post(path).json()["data"]["rows"][0]["category"] == "other"
        now += 15
    assert len(fake.asked) == 1


def test_row_limit_malformed_result_and_privacy(make, caplog):
    for bad in ([], {"oops": "private"}, [dict(item="private")]*301):
        client = make(Statement(rows=bad))
        join(client)
        path = PATH + "/" + start(client, PDF).json()["data"]["job"]
        response = client.post(path)
        assert response.status_code == 422 and "private" not in response.text + caplog.text


def test_distinct_small_expenses_and_two_requests_at_once(make):
    client = make()
    join(client)
    data = b"Date,Details,Debit,Balance\n1/1/25,Tea,12.50,100\n1/1/25,Tea,12.50,87.50\n"
    rows = draft(client, data)
    with ThreadPoolExecutor(2) as pool:
        replies = list(pool.map(lambda key: save(client, rows, key).json()["data"], ["left", "right"]))
    [added] = [r for r in replies if r["changes"]]
    assert len(added["changes"]) == 2 and added["tip"] == dict(count=2, amount=2500, item="Tea")
    assert usage(client, "by_hand") == 1


def test_never_suggest_skipping_medicine(make):
    client = make()
    join(client)
    rows = draft(client, b"Date,Details,Debit\n1/4/25,Apollo Pharmacy,750\n")
    tip = save(client, rows).json()["data"]["tip"]
    assert tip == {"plan": True, "amount": 75000}


def test_three_hundred_rows_are_one_batch(make):
    client = make()
    join(client)
    rows = draft(client, b"Date,Details,Debit,Balance\n" + b"".join(
        f"1/1/25,Tea,1,{300-i}\n".encode() for i in range(300)))
    result = save(client, rows).json()["data"]
    assert len(result["changes"]) == 300 and result["tip"]["amount"] == 30000
    assert client.post(f"/api/batches/{result['batch_id']}/undo").is_success
    assert not save(client, rows).is_success


def test_doubt_about_a_name_does_not_stop_a_row_but_doubt_about_money_does():
    """Live, every name scored 0.29 although each was read rightly; dates and amounts scored 0.92 and more."""
    from app.statement_pdf import extracted
    row = dict(date="01/04/25", item="UPI-SWIGGY", debit="87.50", kind="DR", balance="900.00")
    sure = {k: {"confidence": .95} for k in row}
    def check(**doubts):
        note = {**sure, **{k: {"confidence": v} for k, v in doubts.items()}}
        return extracted({"rows": [row]}, {"rows": [note]}, False)[0]["check"]
    assert not check(item=.29, kind=.29)
    assert check(debit=.29) and check(date=.29) and check(balance=.29)
    single = dict(date="01/04/25", item="UPI-SWIGGY", amount="87.50", kind="DR")
    notes = {**{k: {"confidence": .95} for k in single}, "kind": {"confidence": .29}}
    assert extracted({"rows": [single]}, {"rows": [notes]}, False)[0]["check"], "only kind tells in from out"
