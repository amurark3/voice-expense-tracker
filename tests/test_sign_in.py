"""Signing up, in and out, from the browser's side."""
import json
import logging
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta

import httpx
import pytest

from app import guard
from app.config import Settings, load_settings
from app.rules import INDIA
from app.store import Unavailable
from app.supabase import connect
from tests.calls import BASE, BlockedSarvam, code, join, usage
from tests.supabase import ANNA, BEN, PASSWORD, SETTINGS, FakeSupabase, attach, refusal, sign_in, sign_up

OK = {"success": True, "data": None, "error": None}


@pytest.fixture
def supabase():
    return FakeSupabase()


@pytest.fixture
def new(make, supabase):
    """A new browser."""
    def build(**settings):
        return attach(make(**SETTINGS, **settings), supabase)
    return build


def week(client):
    return client.get("/api/week").json()["data"]


def add(client, item):
    body = {"item": item, "amount": 40, "request_id": item}
    assert client.post("/api/entries", json=body).status_code == 200


def items(client):
    return {entry["item"] for entry in week(client)["entries"]}


def test_is_off_unless_both_settings_are_there(make):
    for missing in SETTINGS:
        client = make(**{**SETTINGS, missing: None})
        assert week(client)["sign_in"] is False
        assert code(sign_up(client), 404) == code(sign_in(client), 404) == "not_found"
    shown = week(make(**SETTINGS))
    assert (shown["sign_in"], shown["signed_in"]) == (True, False)


def test_signing_up_keeps_the_list_and_changes_the_token(new):
    client = new()
    join(client)
    add(client, "chai")
    before = client.cookies["expenses"]
    reply = sign_up(client)
    assert (reply.status_code, reply.json()) == (200, OK)
    assert all(part in reply.headers["set-cookie"] for part in ("HttpOnly", "SameSite=lax", "Secure"))
    assert week(client)["signed_in"] is True and items(client) == {"chai"}
    assert client.cookies["expenses"] != before
    old = new()
    old.cookies.set("expenses", before)
    assert week(old)["language"] is None


def test_a_second_phone_opens_and_joins_the_list(new):
    phone, tablet, laptop = new(), new(), new()
    join(phone)
    add(phone, "chai")
    sign_up(phone)
    assert sign_in(tablet, f" {ANNA.upper()} ").json() == OK and items(tablet) == {"chai"}
    join(laptop)
    add(laptop, "auto")
    sign_in(laptop)
    assert items(phone) == items(tablet) == items(laptop) == {"chai", "auto"}


def test_a_new_account_picks_a_language_first(new):
    client, other = new(), new()
    assert sign_up(client).json() == OK
    shown = week(client)
    assert (shown["language"], shown["signed_in"], shown["entries"]) == (None, True, [])
    assert client.post("/api/entries", json={"item": "x", "amount": 1, "request_id": "a"}).status_code == 401
    join(client, "ta-IN")
    add(client, "chai")
    assert (week(client)["language"], week(client)["signed_in"]) == ("ta-IN", True)
    sign_in(other)
    assert items(other) == {"chai"}


def test_accounts_never_reach_each_other(new):
    anna, ben = new(), new()
    for client, email, item in ((anna, ANNA, "chai"), (ben, BEN, "petrol")):
        join(client)
        add(client, item)
        sign_up(client, email)
    entry, theirs = week(anna)["entries"][0]["id"], week(ben)["entries"][0]["id"]
    assert ben.patch(f"/api/entries/{entry}", json={"amount": 1, "request_id": "x"}).status_code == 404
    assert ben.delete(f"/api/entries/{entry}?request_id=y").status_code == 404
    assert ben.post("/api/batches/1/undo").status_code == 404
    sign_in(anna, BEN)  # the same browser, another person
    assert items(anna) == items(ben) == {"petrol"}
    assert anna.delete(f"/api/entries/{theirs}?request_id=z").status_code == 200
    sign_in(anna, ANNA)
    assert items(anna) == {"chai"} and items(ben) == set()


def test_a_wrong_password_and_an_unknown_email_look_the_same(new):
    client = new()
    join(client)
    before = client.cookies["expenses"]
    sign_up(new())
    wrong, unknown = sign_in(client, password="another one"), sign_in(client, BEN)
    assert code(wrong, 401) == "bad_login" and wrong.content == unknown.content
    assert sign_in(client, password=PASSWORD.strip()).status_code == 401  # spaces belong to the password
    assert client.cookies["expenses"] == before and week(client)["signed_in"] is False


def test_an_email_can_be_used_once(new):
    sign_up(new())
    client = new()
    join(client)
    assert code(sign_up(client), 409) == "email_taken" and week(client)["signed_in"] is False


def test_an_unconfirmed_email_is_not_signed_in(new, supabase):
    supabase.confirms = True
    client = new()
    join(client)
    assert code(sign_up(client), 403) == code(sign_in(client), 403) == "confirm_email"
    assert week(client)["signed_in"] is False


@pytest.mark.parametrize("answer,status,expected", [
    (refusal(422, "weak_password"), 422, "weak_password"), (refusal(422, "email_exists"), 409, "email_taken"),
    (refusal(400, "email_address_invalid"), 422, "invalid"), (refusal(400, "validation_failed"), 422, "invalid"),
    (refusal(400, "user_banned"), 401, "bad_login"),
    (refusal(429, "over_request_rate_limit"), 503, "unavailable"), (refusal(422, "signup_disabled"), 503, "unavailable"),
    (refusal(400, "Private Words"), 503, "unavailable"), (httpx.Response(400, json=["private"]), 503, "unavailable"),
    (httpx.Response(500, text="private"), 503, "unavailable"), (httpx.Response(200, text="private"), 503, "unavailable"),
    (httpx.Response(200, json=["private"]), 503, "unavailable"),
    (httpx.Response(200, json={"access_token": "private"}), 503, "unavailable"),
    (httpx.Response(200, json={"access_token": "private", "user": {"id": "private"}}), 503, "unavailable"),
    (httpx.Response(302, headers={"location": "https://evil.test"}), 503, "unavailable"),
    (httpx.ConnectError("private"), 503, "unavailable"), (httpx.ReadTimeout("private"), 503, "unavailable")])
@pytest.mark.parametrize("ask", [sign_up, sign_in])
def test_other_replies_have_a_code_and_leak_nothing(new, supabase, caplog, ask, answer, status, expected):
    caplog.set_level(logging.DEBUG)
    client = new()
    join(client)
    supabase.answer = answer
    reply = ask(client)
    assert code(reply, status) == expected and week(client)["signed_in"] is False
    assert len(supabase.calls) == 1
    assert "private" not in (caplog.text + reply.text).lower() and "ässword" not in caplog.text


def test_the_reason_for_an_outage_is_logged(new, supabase, caplog):
    supabase.answer = refusal(429, "over_request_rate_limit")
    sign_in(new())
    assert "Supabase: 429 over_request_rate_limit" in caplog.text


@pytest.mark.parametrize("fields", [
    {"email": "x"}, {"email": "a@b"}, {"email": "a b@c.in"}, {"email": "a@b@c.in"}, {"email": "a\0@c.in"}, {"email": "dİvi@mini.in"},
    {"email": "\u212ami@mini.in"}, {"email": "anna@mini.\u0131n"},
    {"email": f"{'a' * 250}@c.in"}, {"email": None}, {"email": ["private"]}, {"password": "1234567"},
    {"password": "a" * 73}, {"password": "ப" * 25}, {"password": None}, {"password": 12345678}])
@pytest.mark.parametrize("path", ["/api/sign-up", "/api/sign-in"])
def test_implausible_input_is_refused_before_calling(new, supabase, caplog, path, fields):
    caplog.set_level(logging.DEBUG)
    reply = new().post(path, json={"email": ANNA, "password": PASSWORD, **fields})
    assert code(reply, 422) == "invalid" and supabase.calls == []
    assert "private" not in caplog.text + reply.text


@pytest.mark.parametrize("password", ["12345678", "a" * 72, "ப" * 24])
def test_passwords_arrive_unchanged(new, supabase, password):
    assert sign_up(new(), f"  {ANNA.title()} ", password).json() == OK
    assert json.loads(supabase.calls[0].content) == {"email": ANNA, "password": password}


@pytest.mark.parametrize("path", ["/api/sign-up", "/api/sign-in"])
def test_other_sites_cannot_sign_a_visitor_in(new, supabase, path):
    sign_up(new())
    client, body = new(), {"email": ANNA, "password": PASSWORD}
    supabase.calls.clear()
    assert code(client.post(path, json=body, headers={"Origin": "https://evil.test"}), 403) == "forbidden"
    for kind in ("text/plain", "application/x-www-form-urlencoded", "multipart/form-data; boundary=x", None):
        reply = client.post(path, content=json.dumps(body), headers={"Content-Type": kind} if kind else {})
        assert code(reply, 422) == "invalid"
    assert code(client.post(path, data=body), 422) == "invalid"
    assert supabase.calls == [] and week(client)["signed_in"] is False
    assert client.post("/api/sign-in", json=body, headers={"Origin": BASE}).status_code == 200


def test_only_the_account_number_is_kept(new, supabase, store, caplog):
    caplog.set_level(logging.DEBUG)
    client = new()
    join(client)
    sign_up(client)
    sign_in(client, password="wrong guess")
    with store._db() as db:
        kept = str([tuple(row) for table in ("accounts", "visitors", "lists", "usage", "results", "talks")
                    for row in db.execute(f"SELECT * FROM {table}").fetchall()])
    assert supabase.people[ANNA][1] in kept and client.cookies["expenses"] not in kept
    for secret in ("private", "ässword", "wrong guess", "secret-"):
        assert secret not in kept + caplog.text + str(client.cookies)


@pytest.fixture
def clock(monkeypatch):
    now = [datetime.now(INDIA).replace(hour=12, minute=1)]
    monkeypatch.setattr(guard, "arrival", lambda: now[0])
    return now


def tries(client, count, email=ANNA):
    return [sign_in(client, email, "wrong password").status_code for _ in range(count)]


@pytest.fixture
def place(new):
    """A browser on a network of its own."""
    def build(address, **settings):
        client = new(trust_proxy=True, **settings)
        client.headers["X-Forwarded-For"] = address
        return client
    return build


def test_guesses_for_one_email_from_one_network_are_limited(place, clock):
    client = place("1.1.1.1", logins_per_email=2, logins_per_email_a_day=5)
    sign_up(place("2.2.2.2"))
    assert tries(client, 3) == [401, 401, 429]
    assert tries(client, 1, f" {ANNA.upper()}") == [429]
    assert sign_in(client).status_code == 429  # even the right one, or guessing would still work
    assert tries(client, 1, BEN) == [401]
    clock[0] += timedelta(minutes=15)
    assert tries(client, 3) == [401, 401, 429]
    clock[0] += timedelta(minutes=15)
    assert tries(client, 2) == [401, 429]  # the fifth of the day was the last
    clock[0] += timedelta(days=1)
    assert sign_in(client).status_code == 200


def test_one_network_cannot_lock_the_owner_out(place, clock):
    sign_up(place("2.2.2.2"))
    guesser = place("1.1.1.1")
    for _ in range(4):
        tries(guesser, 11)
        clock[0] += timedelta(minutes=15)
    assert tries(guesser, 1) == [429]
    assert sign_in(place("2.2.2.2")).status_code == 200


def test_wrong_passwords_for_one_email_have_a_limit_across_networks(place, clock):
    sign_up(place("9.9.9.9"))
    seen = [tries(place(f"1.1.1.{n}", wrong_passwords_per_email_a_day=3), 1)[0] for n in range(5)]
    assert seen == [401, 401, 401, 429, 429]


def test_only_a_wrong_password_counts_against_the_email(place, supabase, clock):
    wrong = "login.wrong"
    client = place("1.1.1.1", wrong_passwords_per_email_a_day=2)
    sign_up(client)
    assert [sign_in(client).status_code for _ in range(4)] == [200] * 4 and usage(client, wrong) == 0
    supabase.answer = httpx.ConnectError("away")
    assert [sign_in(client).status_code for _ in range(3)] == [503] * 3 and usage(client, wrong) == 0
    supabase.answer = None
    assert tries(client, 2) == [401, 401] and usage(client, wrong) == 2
    assert sign_in(client).status_code == 429


def test_guesses_from_one_network_are_limited(new, clock):
    client = new(logins_per_network=2, network_per_day=3)
    assert [tries(client, 1, f"{n}@example.com") for n in range(3)] == [[401], [401], [429]]
    assert sign_up(client, "new@example.com").status_code == 429
    clock[0] += timedelta(minutes=15)
    assert [tries(client, 1, f"{n}@example.com") for n in range(2)] == [[401], [429]]


def test_sign_ups_from_one_network_have_a_lower_limit(place, clock):
    client = place("1.1.1.1")
    assert [sign_up(client, f"{n}@example.com").status_code for n in range(6)] == [200] * 5 + [429]
    assert sign_in(client, "0@example.com").status_code == 200
    assert sign_up(place("2.2.2.2"), "5@example.com").status_code == 200
    clock[0] += timedelta(minutes=15)
    assert sign_up(client, "6@example.com").status_code == 200


def test_attempts_on_one_email_run_one_at_a_time(new, supabase):
    held = BlockedSarvam("listen")

    def slow(request):
        held.listen(b"", "", "")
        return supabase(request)

    client = attach(new(), slow)
    with client, ThreadPoolExecutor(1) as pool:
        first = pool.submit(sign_up, client)
        held.wait_for()
        assert code(sign_in(client), 409) == "busy" and usage(client, "login.email.day") == 1
        held.gate.set()
        assert first.result().status_code == 200


def test_the_exchange_takes_ten_seconds_at_most(make):
    limits = make(**SETTINGS).app.state.supabase.http.timeout
    assert limits.connect + limits.read <= 10


def test_a_database_failure_is_reported_and_signing_in_works_later(new, store, monkeypatch):
    client = new()

    def broken(*_):
        raise Unavailable

    with monkeypatch.context() as patched:
        patched.setattr(store, "sign_in", broken)
        assert code(sign_up(client), 503) == "unavailable"
    assert sign_in(client).json() == OK


def test_signing_out_ends_only_this_browser(new):
    phone, laptop = new(), new()
    join(phone)
    add(phone, "chai")
    sign_up(phone)
    sign_in(laptop)
    token = phone.cookies["expenses"]
    assert phone.post("/api/sign-out").json() == OK
    assert "expenses" not in phone.cookies and week(phone)["language"] is None
    phone.cookies.set("expenses", token)
    assert week(phone)["language"] is None
    assert items(laptop) == {"chai"}


def test_signing_out_everywhere(new):
    phone, laptop, ben = new(), new(), new()
    join(phone)
    add(phone, "chai")
    sign_up(phone)
    sign_in(laptop)
    join(ben)
    sign_up(ben, BEN)
    assert phone.post("/api/sign-out-everywhere").json() == OK
    assert "expenses" not in phone.cookies
    assert week(phone)["language"] is None and week(laptop)["signed_in"] is False
    assert week(ben)["signed_in"] is True
    sign_in(laptop)
    assert items(laptop) == {"chai"}


@pytest.mark.parametrize("path", ["/api/sign-out", "/api/sign-out-everywhere"])
def test_signing_out_without_an_account_loses_nothing(new, path):
    client = new()
    join(client)
    add(client, "chai")
    assert client.post(path).status_code == 200
    assert items(client) == {"chai"}


def test_a_late_reply_does_not_bring_back_the_old_token(new):
    client = new()
    join(client)
    sign_up(client)
    assert "set-cookie" not in client.get("/api/week").headers


@pytest.mark.parametrize("signed_in", [True, False])
def test_deleting_everything(new, signed_in):
    client, other = new(), new()
    join(client)
    add(client, "chai")
    if signed_in:
        sign_up(client)
        sign_in(other)
    assert client.delete("/api/me").json() == OK
    assert "expenses" not in client.cookies
    assert week(client)["language"] is None and week(other)["language"] is None
    assert code(client.delete("/api/me"), 401) == "no_visitor"
    if signed_in:
        sign_in(client)
        assert week(client)["entries"] == [] and week(client)["language"] is None


@pytest.mark.parametrize("call", [("DELETE", "/api/me"), ("POST", "/api/sign-out"),
                                  ("POST", "/api/sign-out-everywhere")])
def test_other_sites_cannot_sign_out_or_delete(new, call):
    client = new()
    join(client)
    assert client.request(*call, headers={"Origin": "https://evil.test"}).status_code == 403
    assert week(client)["language"] == "hi-IN"


def test_the_settings_come_from_the_environment(monkeypatch):
    monkeypatch.setenv("SUPABASE_URL", f"{SETTINGS['supabase_url']}/")
    monkeypatch.setenv("SUPABASE_PUBLISHABLE_KEY", "key")
    supabase = connect(load_settings())
    assert (supabase.url, supabase.key) == (SETTINGS["supabase_url"], "key")
    assert connect(Settings()) is None


@pytest.mark.parametrize("url", ["project.supabase.test", "http://project.supabase.test", "https://", "https://a.test/b",
                                 "https://a.test?x=1", "https://u:p@a.test"])
def test_a_wrong_address_stops_the_start(url):
    with pytest.raises(ValueError, match="SUPABASE_URL"):
        connect(Settings(**{**SETTINGS, "supabase_url": url}))
