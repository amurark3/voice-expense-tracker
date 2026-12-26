"""Only fake Document AI calls, including on a restart or a cancelled read."""
import base64
import json
from types import SimpleNamespace

import pytest

from tests.calls import code, join, usage
from tests.fakes import FakeSarvam

PNG = base64.b64decode("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk+A8AAQUBAScY42YAAAAASUVORK5CYII=")
BILL = dict(kind="receipt", shop="Asha", date="2025-01-01", total=1200,
            items=[{"name": "rice", "amount": 900}, {"name": "tea", "amount": 300}])
PATH = "/api/bills"


class Documents(FakeSarvam):
    def __init__(self, *statuses, fail_at=None, annotations=None, **fields):
        super().__init__()
        self.client = SimpleNamespace(doc_ai=self)
        self.calls, self.statuses = [], list(statuses)
        self.fail_at, self.fields, self.annotations = fail_at, {**BILL, **fields}, annotations or {}

    def called(self, operation, options):
        assert options["max_retries"] == 0 and options["timeout_in_seconds"] == (20 if operation == "extract" else 5)
        self.calls.append(operation)
        if self.fail_at == operation:
            raise TimeoutError("private data")

    def extract(self, *, file, schema, instructions, output_format, request_options, **options):
        self.called("extract", request_options)
        self.file, self.options = file, options
        assert output_format == "json" and "items" in json.loads(schema)["properties"]
        assert "instructions" in instructions
        return SimpleNamespace(job_id="remote-id", status="pending")

    def get_status(self, job_id, *, request_options):
        self.called("status", request_options)
        assert job_id == "remote-id"
        return SimpleNamespace(job_id=job_id, status=self.statuses.pop(0) if self.statuses else "completed")

    def get_results(self, job_id, *, request_options):
        self.called("results", request_options)
        return SimpleNamespace(job_id=job_id, type="extract", status="completed",
                               result=self.fields, annotations=self.annotations)


def upload(client, data=PNG):
    return client.post(PATH, content=data, headers={"Content-Type": "image/png"})


def begin(client):
    join(client)
    response = upload(client)
    assert response.status_code == 200 and "remote-id" not in response.text
    return PATH + "/" + response.json()["data"]["job"]


def read(make, **fields):
    client = make(Documents(**fields))
    path = begin(client)
    result = client.post(path)
    assert result.status_code == 200
    assert not client.get("/api/week").json()["data"]["entries"]
    return result.json()["data"]


def test_poll_is_private_throttled_and_survives_a_restart(make, monkeypatch):
    from app import bill_jobs
    now = 123456
    monkeypatch.setattr(bill_jobs, "clock", lambda: now)
    docs = Documents("running")
    client, other = make(docs), make(docs)
    assert code(upload(client), 401) == "no_visitor"
    path = begin(client)
    assert docs.file == [("bill.png", PNG, "image/png")]
    join(other)
    assert code(other.post(path), 404) == code(other.delete(path), 404) == "not_found"
    for _ in range(2):
        assert client.post(path).json()["data"] == {"waiting": True}
    assert docs.calls == ["extract", "status"]
    restarted = make(docs)
    restarted.cookies.update(client.cookies)
    now += 4
    result = restarted.post(path).json()["data"]
    assert result["total"] == 120000 and result["shop"] == "Asha" and result["date"] == BILL["date"]
    assert [row["amount"] for row in result["items"]] == [90000, 30000]
    assert docs.calls == ["extract", "status", "status", "results"]
    assert usage(client, "sarvam") == 4 and usage(client, "bill") == 1
    assert client.post(path).json()["data"] == {"waiting": True}
    now += 3
    assert client.post(path).json()["data"] == result
    assert docs.calls[-2:] == ["status", "results"] and usage(client, "sarvam") == 6


def test_cancel_and_expiry(make, monkeypatch):
    from app import bill_jobs
    docs = Documents()
    client = make(docs)
    path = begin(client)
    assert client.delete(path).json()["success"]
    assert client.post(path).status_code == 404
    path = begin(client)
    monkeypatch.setattr(bill_jobs, "clock", lambda: 10**11)
    assert client.post(path).status_code == 404
    assert docs.calls == ["extract"] * 2


@pytest.mark.parametrize("value", [b"", b"fake", PNG[:36], PNG[:-1], PNG[:45] + b"x" + PNG[46:],
                                   b"\xff\xd8\xffjunk\xff\xd9", b"RIFF1234WEBP"])
def test_rejects_spoofs_before_charging(make, value):
    client = make()
    join(client)
    assert upload(client, value).status_code == 415
    assert usage(client, "bill") == 0


def test_limits(make):
    docs = Documents()
    client = make(docs, network_per_day=6)
    join(client)
    assert upload(client, PNG + bytes(2**21)).status_code == 413
    for _ in range(5):
        assert upload(client).status_code == 200
    assert code(upload(client), 429) == "limit"
    other = make(docs, network_per_day=6)
    join(other)
    assert upload(other).status_code == 200
    assert code(upload(other), 429) == "limit"
    assert len(docs.calls) == 6


@pytest.mark.parametrize("limit", [0, 1, 2])
def test_each_call_obeys_shared_ceiling(make, limit):
    docs = Documents()
    client = make(docs, sarvam_calls_per_day=limit)
    if limit:
        response = client.post(begin(client))
    else:
        join(client)
        response = upload(client)
    assert code(response, 429) == "limit" and len(docs.calls) == limit


@pytest.mark.parametrize("failure", ["extract", "failed", "rejected"])
def test_no_raw_failures(make, failure, caplog):
    client = make(Documents(failure if failure in ("failed", "rejected") else "completed",
                            fail_at=failure))
    join(client)
    response = upload(client)
    if failure != "extract":
        response = client.post(PATH + "/" + response.json()["data"]["job"])
    assert response.status_code == 503
    assert "private data" not in caplog.text + response.text


@pytest.mark.parametrize("fields,reason", [
    (dict(kind="other"), "bill_other"), (dict(kind=[]), "bill_other"),
    (dict(kind="upi", payment="pending"), "bill_pending"), (dict(payment="failed"), "bill_declined"),
    (dict(kind="upi"), "bill_unpaid"), (dict(kind="upi", payment="paid", annotations={"payment": {"confidence": .3}}), "bill_unpaid"),
    *[(dict(total=value), "bill_missing") for value in [0, None, True, "12e3", -1, 1.001, 1000001, {}]]])
def test_no_offer(make, fields, reason):
    assert read(make, **fields) == {"reason": reason}


def test_review_marks_only_reliable_fields_as_certain(make):
    sure = {"confidence": .98}
    data = read(make, kind="upi", payment="paid", date="wrong", shop="  <b>\0 Test  ",
                total="1200.05", annotations={"shop": sure, "payment": sure, "total": {"confidence": .5},
                                              "items": [{"name": sure, "amount": sure}]})
    assert data["shop"] == "<b> Test" and data["total"] == 120005
    assert data["date"] == data["today"] and set(data["check"]) == {"date", "total"}
    assert not data["items"][0]["check"] and data["items"][1]["check"]


def test_lengths_dates_malformed_items_and_confidence(make):
    data = read(make, shop="x" * 10000, date="2999-11-01", items=[None, {"amount": -9}, {"name": "hi"}] * 60,
                annotations={"date": {"confidence": 1}, "shop": {"confidence": 1}, "total": {"confidence": True}})
    assert len(data["shop"]) == 60 and set(data["check"]) == {"date", "shop", "total"}
    assert data["date"] == "2999-11-01" and 0 < len(data["items"]) <= 50
    assert all(row["check"] for row in data["items"])
    assert read(make, shop={}, items={})["shop"] == ""


def test_real_sdk_serializes_one_in_memory_image_to_fake_transport(make):
    import httpx
    from sarvamai import SarvamAI
    from app.sarvam import Sarvam

    sent = []

    def fake(request):
        sent.append(request.read())
        return httpx.Response(201, json=dict(job_id="job1", status="pending", run_id="1"))

    with httpx.Client(transport=httpx.MockTransport(fake), trust_env=False) as http:
        client = make(Sarvam(SarvamAI(api_subscription_key="fake", httpx_client=http)))
        begin(client)
    assert len(sent) == 1 and sent[0].count(PNG) == 1
    assert b'name="file"; filename="bill.png"' in sent[0]


def test_jpeg_frame_and_scan_headers():
    from app.bill_photo import image_type
    image = base64.b64decode(
        "/9j/4AAQSkZJRgABAQAAAQABAAD/2wBDAP//////////////////////////////////////////////////////////////////////////////////////"
        "2wBDAf//////////////////////////////////////////////////////////////////////////////////////wAARCAABAAEDASIAAhEBAxEB/8QA"
        "FQABAQAAAAAAAAAAAAAAAAAAAAX/xAAUEAEAAAAAAAAAAAAAAAAAAAAA/8QAFAEBAAAAAAAAAAAAAAAAAAAAAP/EABQRAQAAAAAAAAAAAAAAAAAAAAD/2gAM"
        "AwEAAhEDEQA/AKgA/9k=")
    assert image_type(image) == "image/jpeg"
    assert image_type(image[:-1]) is None


def test_late_result_is_discarded_even_if_it_was_ready(make, monkeypatch):
    from app import bill_jobs
    times = iter((100, 101, 220))
    monkeypatch.setattr(bill_jobs, "clock", lambda: next(times))
    client = make(Documents())
    assert code(client.post(begin(client)), 404) == "not_found"


def test_rejects_an_answer_for_the_wrong_job(make):
    docs = Documents()
    docs.get_results = lambda *args, **kwargs: SimpleNamespace(job_id="someone-else", type="extract")
    client = make(docs)
    assert code(client.post(begin(client)), 503) == "unavailable"


@pytest.mark.parametrize("failure", ["status", "results"])
def test_two_transient_failures_then_success(make, monkeypatch, failure):
    from app import bill_jobs
    now = 500
    monkeypatch.setattr(bill_jobs, "clock", lambda: now)
    docs = Documents(fail_at=failure)
    client = make(docs)
    path = begin(client)
    for _ in range(2):
        assert client.post(path).json()["data"] == {"waiting": True}
        now += 3
    docs.fail_at = None
    now = 619
    assert client.post(path).json()["data"]["shop"] == "Asha"
    now += 1
    assert client.post(path).status_code == 404
    assert docs.calls.count("extract") == 1 and docs.calls.count(failure) == 3


def test_partial_result_requires_total_and_marks_everything(make):
    sure = {"confidence": .99}
    notes = {key: sure for key in ("shop", "category", "total", "date", "payment")}
    notes["items"] = [{"name": sure, "amount": sure}] * 2
    docs = Documents("partially_completed", annotations=notes, category="fuel")
    client = make(docs)
    data = client.post(begin(client)).json()["data"]
    assert set(data["check"]) == {"shop", "date", "total", "category"}
    assert data["incomplete"] and all(row["check"] for row in data["items"])
    for fields, reason in [({"total": None}, "bill_missing"), ({"payment": "pending"}, "bill_pending")]:
        client = make(Documents("partially_completed", **fields))
        assert client.post(begin(client)).json()["data"] == {"reason": reason}


def test_submit_budget_and_distinct_idempotency(make):
    docs = Documents()
    client = make(docs)
    begin(client)
    first = docs.options
    assert first["mode"] == "basic" and first["language"] == "indic"
    assert first["idempotency_key"]
    assert upload(client).status_code == 200
    assert first["idempotency_key"] != docs.options["idempotency_key"]
    assert docs.calls == ["extract", "extract"]


def test_reader_configuration():
    from app import bill_reader
    assert (bill_reader.MODE, bill_reader.LANGUAGE) == ("basic", "indic")
    docs = Documents()
    meter = SimpleNamespace(document=lambda call: call(docs.client))
    bill_reader.submit(meter, PNG, "image/png", mode="advanced", language="en-IN")
    assert (docs.options["mode"], docs.options["language"]) == ("advanced", "en-IN")
