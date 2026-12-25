import asyncio
import logging
import subprocess
import sys

import pytest
from starlette.requests import Request

from app.limits import client_network
from app.sarvam import Sarvam
from tests.calls import BASE, code, join, record, usage, write
from tests.fakes import CHAI, FakeSarvam, ask, done


def test_limits(make):
    client = make(FakeSarvam(replies=[done(CHAI)] * 3), recordings_per_day=1)
    join(client)
    assert record(client, "r1").status_code == 200
    assert record(client, "r2").json()["error"]["code"] == "limit"
    assert client.get("/api/week").status_code == 200


def test_bad_uploads(make):
    client = make(Sarvam(None))
    join(client)
    assert code(record(client, audio=b"x" * 2_100_000), 413) == "too_large"
    assert code(record(client, kind="text/html"), 415) == "bad_audio"
    assert code(record(client, audio=b""), 415) == "bad_audio"


def test_other_sites_cannot_write(make):
    client = make()
    response = client.put("/api/settings", json={"language": "hi-IN"}, headers={"Origin": "https://evil.test"})
    assert response.status_code == 403


def test_transcripts_are_not_logged(make, caplog):
    caplog.set_level(logging.DEBUG)
    client = make(FakeSarvam(heard="private words", replies=["bad", "bad"]))
    join(client)
    assert record(client).json()["error"]["code"] == "not_understood"
    assert "private words" not in caplog.text


def test_page_is_phone_ready_and_locked_down(make):
    page = make().get("/")
    assert "viewport-fit=cover" in page.text
    assert "script-src 'self'" in page.headers["content-security-policy"]
    assert "microphone=(self)" in page.headers["permissions-policy"]


@pytest.mark.parametrize("call", [
    lambda c: c.post("/api/sentences", content=b"{private", headers={"Content-Type": "application/json"}),
    lambda c: c.post("/api/sentences", json={"text": "  ", "request_id": "t"}),
    lambda c: c.post("/api/sentences", json={"text": "private", "request_id": "x" * 65}),
    lambda c: c.post("/api/sentences", json={"text": "private" * 100, "request_id": "t"}),
    lambda c: c.post("/api/recordings", data={"request_id": "r"}),
    lambda c: c.delete(f"/api/entries/{2 ** 70}?request_id=d"),
    lambda c: c.delete("/api/entries/1")])
def test_malformed_requests_use_the_envelope(make, call):
    client = make()
    join(client)
    response = call(client)
    assert code(response, 422) == "invalid" and "private" not in response.text


def test_upload_is_refused_before_it_is_all_read(make):
    client = make()
    join(client)
    head = b'--x\r\nContent-Disposition: form-data; name="audio"; filename="a"\r\n\r\n'
    read, sent = [], []

    async def receive():
        read.append(1)
        return {"type": "http.request", "body": head if len(read) == 1 else b"x" * 100_000, "more_body": True}

    async def send(message):
        sent.append(message)

    # Called directly, because the test client reads the whole body itself first.
    headers = {"host": "testserver", "content-type": "multipart/form-data; boundary=x", "content-length": "10",
               "cookie": "; ".join(f"{k}={v}" for k, v in client.cookies.items())}
    scope = {"type": "http", "method": "POST", "path": "/api/recordings", "query_string": b"", "scheme": "https",
             "headers": [(k.encode(), v.encode()) for k, v in headers.items()], "client": ("1.2.3.4", 1)}
    asyncio.run(client.app(scope, receive, send))
    assert sent[0]["status"] == 413 and b"too_large" in sent[1]["body"]
    assert len(read) == 22


@pytest.mark.parametrize("limit", ["network_per_day", "global_per_day"])
def test_shared_limits_spare_the_visitors_own(make, limit):
    client = make(FakeSarvam(replies=[done(CHAI)] * 2), **{limit: 1})
    join(client)
    assert record(client, "r1").status_code == 200
    assert code(record(client, "r2"), 429) == "limit"
    assert code(write(client), 429) == "limit"
    assert usage(client, "recording") == 1


def test_a_retry_after_a_failure_is_counted_once(make):
    sarvam = FakeSarvam(replies=[done(CHAI)], fail=True)
    client = make(sarvam, recordings_per_day=1)
    join(client)
    assert code(record(client), 503) == "unavailable"
    sarvam.fail = False
    assert record(client).status_code == 200
    assert code(record(client, "r2"), 429) == "limit"


def test_silence_is_counted_every_time(make):
    sarvam = FakeSarvam(heard="")
    client = make(sarvam, recordings_per_day=2)
    join(client)
    assert [record(client).status_code for _ in range(4)] == [422, 422, 429, 429]
    assert len(sarvam.listened) == 2


def test_only_a_few_retries_are_free(make):
    client = make(FakeSarvam(fail=True), recordings_per_day=1)
    join(client)
    assert [record(client).status_code for _ in range(5)] == [503, 503, 503, 429, 429]


def test_speech_has_its_own_limit(make):
    client = make(FakeSarvam(replies=[ask("Kitna?")]), recordings_per_day=1)
    join(client)
    write(client, "petrol")
    assert client.post("/api/speech").status_code == 200
    join(client, "ta-IN")  # otherwise the kept audio is played again
    assert code(client.post("/api/speech"), 429) == "limit"


@pytest.mark.parametrize("trust,statuses", [(True, [200, 429, 200]), (False, [200, 429, 429])])
def test_proxy_address_counts_only_when_trusted(make, trust, statuses):
    client = make(FakeSarvam(replies=[done(CHAI)] * 3), network_per_day=1, trust_proxy=trust)
    join(client)
    # Only the last address was added by our proxy. The first can be made up by the sender.
    seen = [client.post("/api/sentences", json={"text": "chai 40", "request_id": f"t{n}"},
                        headers={"X-Forwarded-For": sent}).status_code
            for n, sent in enumerate(["1.1.1.1, 203.0.113.7", "2.2.2.2, 203.0.113.7", "2.2.2.2, 203.0.113.8"])]
    assert seen == statuses
    with client.app.state.store._db() as db:
        stored = str([tuple(row) for row in db.execute("SELECT * FROM usage").fetchall()])
    assert "203.0.113" not in stored and "testclient" not in stored


def test_unexpected_errors_reveal_nothing(make, caplog):
    class Broken(FakeSarvam):
        def listen(self, *_):
            raise RuntimeError("private words")

    client = make(Broken())
    join(client)
    response = record(client)
    assert code(response, 500) == "unavailable"
    assert "content-security-policy" in response.headers
    assert "private words" not in caplog.text + response.text
    assert "RuntimeError on /api/recordings" in caplog.text


@pytest.mark.parametrize("origin,status", [
    (BASE, 200), ("null", 403), ("", 403), ("http://[", 403), ("https://", 403), ("https://testserver.evil.test", 403), ("https://testserver:444", 403)])
def test_origin_must_be_ours(make, origin, status):
    response = make().put("/api/settings", json={"language": "hi-IN"}, headers={"Origin": origin})
    assert response.status_code == status
    if status == 403:
        assert code(response, 403) == "forbidden"


def test_a_write_without_an_origin_is_allowed(make):
    assert make().put("/api/settings", json={"language": "hi-IN"}).status_code == 200


def test_an_origin_without_a_host_never_matches(make):
    headers = {"Origin": "null", "Host": ""}
    assert code(make().put("/api/settings", json={"language": "hi-IN"}, headers=headers), 403) == "forbidden"


@pytest.mark.parametrize("lines,network", [
    (["1.1.1.1", "203.0.113.7"], "203.0.113.7"), (["9.9.9.9, 203.0.113.7:4431"], "203.0.113.7"),
    (["[2001:db8::1]:443"], "2001:db8::/64"), (["2001:db8::2"], "2001:db8::/64"),
    (["::ffff:203.0.113.7"], "203.0.113.7"), (["nonsense"], "10.0.0.1"), (["1.2.3.4, "], "10.0.0.1"),
    ([], "10.0.0.1")])
def test_the_network_comes_from_our_proxy(lines, network):
    scope = {"type": "http", "client": ("10.0.0.1", 1),
             "headers": [(b"x-forwarded-for", line.encode()) for line in lines]}
    assert client_network(Request(scope), trust_proxy=True) == network
    assert client_network(Request(scope), trust_proxy=False) == "10.0.0.1"


def test_a_wrong_audio_type_is_not_counted(make):
    client = make()
    join(client)
    assert code(record(client, kind="text/html"), 415) == "bad_audio"
    assert usage(client, "recording") == 0


@pytest.mark.parametrize("secure", [True, False])
def test_https_is_required_only_when_cookies_are_secure(make, secure):
    assert ("strict-transport-security" in make(secure_cookie=secure).get("/").headers) is secure


def test_the_cookie_is_renewed_on_later_visits(make):
    client = make()
    client.cookies.set("expenses", "made up")
    assert "set-cookie" not in client.get("/").headers
    client.cookies.clear()
    assert "set-cookie" not in client.get("/").headers
    first = join(client).headers["set-cookie"]
    assert client.get("/").headers["set-cookie"] == first and "private" in client.get("/").headers["cache-control"]
    assert join(client, "ta-IN").headers["set-cookie"] == first


def test_the_real_app_starts_and_does_not_log_addresses(tmp_path):
    script = ("import logging, app.server as s; "
              "assert logging.getLogger('uvicorn.access').disabled and s.app.openapi_url is None")
    run = subprocess.run([sys.executable, "-c", script], capture_output=True,
                         env={"SARVAM_API_KEY": "not-a-key", "EXPENSES_DB": str(tmp_path / "s.db")})
    assert run.returncode == 0, run.stderr


def test_needs_a_visitor_everywhere(make):
    client = make()
    calls = [write(client), client.patch("/api/entries/1", json={"amount": 1, "request_id": "a"}),
             client.delete("/api/entries/1?request_id=a"), client.post("/api/batches/1/undo"),
             client.delete("/api/talk"), client.post("/api/speech"), client.post("/api/summary"),
             client.post("/api/summary/audio")]
    assert {code(response, 401) for response in calls} == {"no_visitor"}


def test_new_visitors_are_limited_per_network(make):
    client = make(network_per_day=1)
    join(client)
    join(client, "ta-IN")
    client.cookies.clear()
    assert code(client.put("/api/settings", json={"language": "hi-IN"}), 429) == "limit"


def test_static_files_and_hidden_docs(make):
    client = make()
    words = client.get("/static/i18n/hi-IN.json")
    assert words.status_code == 200 and "content-security-policy" in words.headers
    for path in ("/docs", "/redoc", "/openapi.json", "/api/nothing"):
        assert code(client.get(path), 404) == "not_found"
    assert client.get("/api/week").headers["cache-control"] == "no-store"


def test_importing_the_app_needs_no_key():
    run = subprocess.run([sys.executable, "-c", "import app.main"], env={}, capture_output=True)
    assert run.returncode == 0
