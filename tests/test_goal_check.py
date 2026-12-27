"""Can I buy this: a check that writes nothing, from the goal, this month's income and what is usual."""
from datetime import datetime

import pytest

from app.rules import INDIA
from tests.calls import code, join, usage, write
from tests.fakes import CHAI, FakeSarvam, ask, done, wish
from tests.old_limit import set_limit

NOW = datetime(2026, 12, 26, 12, 0, tzinfo=INDIA)  # six days left, with today
PHONES = dict(item="headphones", category="home_items")
TABLES = ("lists", "goals", "entries", "batches", "talks", "results", "usage", "spoken", "shown_names")


@pytest.fixture
def build(make, monkeypatch):
    """A client on the fixed day. goal: with a monthly limit left over from before, which must not count anywhere."""
    monkeypatch.setattr("app.guard.arrival", lambda: NOW)

    def with_replies(*replies, goal=True):
        client = make(FakeSarvam(replies=replies))
        join(client, "en-IN")
        if goal:
            set_limit(client.app.state.store, 1, NOW.date())
        return client
    return with_replies


def check(client, amount, **more):
    return client.post("/api/goal/check", json={"amount": amount, **more})


def everything(client):
    with client.app.state.store._db() as db:
        return {table: sorted(str(dict(row)) for row in db.execute(f"SELECT * FROM {table}").fetchall()) for table in TABLES}


def income(client, amount, request="pay"):
    sent = dict(flow="income", item="Salary", kind="salary", amount=amount*100, date="2026-12-01", request_id=request)
    reply = client.post("/api/money", json=sent)
    assert reply.status_code == 200, reply.text


def test_without_a_goal_or_income_it_says_what_the_voice_says(build):
    client = build(wish("afford", price=300, **PHONES))
    found = check(client, 300).json()["data"]
    assert (found["goal"], found["price"]) == (None, 300)
    assert found["text"] == write(client, "can I buy headphones for 300").json()["data"]["answer"]
    assert found["text"] == "I can't say that for sure yet. About two weeks of expenses are enough."


def test_income_that_was_written_down_counts(build):
    client = build()
    income(client, 10000)
    client.post("/api/entries", json=dict(item="rent", amount=7000, category="rent_society", request_id="r", date="2026-12-02"))
    assert check(client, 1000).json()["data"]["text"] == "After that, 2000 rupees of this month’s income would be left."
    assert check(client, 3500).json()["data"]["text"] == "That is 500 rupees more than is left of this month’s income."
    client.post("/api/entries", json=dict(item="fees", amount=4000, category="school_tuition", request_id="f", date="2026-12-03"))
    assert "That is 900 rupees more" in check(client, 900).json()["data"]["text"]


def test_it_needs_no_model_and_can_be_read_aloud(build):
    client = build()
    sarvam = client.app.state.sarvam
    before = everything(client)
    text = check(client, 300).json()["data"]["text"]
    assert usage(client, "sarvam") == 0 and everything(client) == before
    for _ in range(2):
        assert client.post("/api/goal/check/speech", json={"amount": 300}).content == b"mp3"
    after = everything(client)
    assert usage(client, "sarvam") == 1 and all(after[t] == before[t] for t in ("goals", "entries", "batches", "talks", "results"))
    assert text.startswith("I can't say that for sure yet.")
    assert sarvam is client.app.state.sarvam


@pytest.mark.parametrize("sent", [{}, {"amount": 0}, {"amount": -5}, {"amount": "300"}, {"amount": 10 ** 9},
                                  {"amount": 5, "thing": "x" * 501}])
def test_what_is_no_price_is_refused(build, sent):
    assert code(build().post("/api/goal/check", json=sent), 422) == "invalid"


def test_someone_unknown_checks_nothing(make):
    assert code(check(make(), 300), 401) == "no_visitor"


# After a check by voice, three sentences that look alike and must not be mixed up.

ASKED = wish("afford", price=4000, **PHONES)
BOUGHT = done(dict(type="add", item="headphones", amount=300, category="home_items"))


def items(client):
    return [(one["item"], one["amount"]) for one in client.get("/api/week").json()["data"]["entries"]]


def test_should_i_buy_it_saves_nothing(build):
    client = build(ASKED, wish("afford", price=300, **PHONES))
    write(client, "headphones for 4000, can I buy them", "a")
    reply = write(client, "should I buy it for 300?", "b").json()["data"]
    assert reply["kind"] == "answered" and reply["purchase"]["amount"] == 300 and items(client) == []


def test_should_i_buy_it_saves_nothing_even_when_the_model_adds_it(build):
    client = build(ASKED, BOUGHT, {"paid": 0.1}, BOUGHT, ask("Did you buy them?"))
    write(client, "headphones for 4000, can I buy them", "a")
    assert write(client, "should I buy it for 300?", "b").json()["data"]["question"] == "Did you buy them?"
    assert items(client) == []


def test_i_bought_it_is_one_expense_and_the_model_knows_what_it_is(build):
    client = build(ASKED, BOUGHT, {"paid": 0.95})
    write(client, "headphones for 4000, can I buy them", "a")
    assert len(write(client, "I bought it for 300", "b").json()["data"]["changes"]) == 1
    assert items(client) == [("headphones", 300)]
    talk = str(client.app.state.sarvam._sarvam.asked[-1][1:])
    assert "headphones" in talk and "4000" not in talk


@pytest.mark.parametrize("text", ["I didn't buy it", "I didn’t buy it.", "maine nahi liya", "नहीं लिया", "never mind"])
def test_i_did_not_buy_it_changes_nothing_and_costs_nothing(build, text):
    client = build(done(CHAI), ASKED)
    write(client, "chai 40", "z")
    write(client, "headphones for 4000, can I buy them", "a")
    reply = write(client, text, "b").json()["data"]
    assert (reply["answer"], reply["changes"]) == ("All right, we'll leave it.", []) and items(client) == [("chai", 40)]


def test_an_ordinary_expense_after_a_check_costs_what_it_always_does(build):
    client = build(ASKED, done(CHAI))
    write(client, "headphones for 4000, can I buy them", "a")
    assert client.get("/api/week").json()["data"]["question"] is None
    assert write(client, "chai 40", "b").json()["data"]["changes"]
    sarvam = client.app.state.sarvam._sarvam
    assert len(sarvam.asked) == 2 and sarvam.decided == []


def test_check_after_a_day_away(build, monkeypatch):
    """The daily browser-use date is bookkeeping. Checking a price leaves the book unchanged."""
    monkeypatch.setattr("app.accounts.today_india", lambda: NOW.date())
    client = build()
    store = client.app.state.store
    with store._db(write=True) as db:
        db.execute("UPDATE visitors SET used='2000-01-01'")
    before = everything(client)
    assert check(client, 300).status_code == 200
    assert everything(client) == before
    with store._db() as db:
        assert db.execute("SELECT used FROM visitors").fetchone()[0] == NOW.date().isoformat()


def test_a_voice_is_only_for_the_answer_on_screen(build):
    client = build()
    data = check(client, 300).json()["data"]
    assert (data["today"], data["language"]) == ("2026-12-26", "en-IN")
    url = f"/api/goal/check/speech?id={data['id']}"
    assert code(client.post(url, json={"amount": 400}), 404) == "not_found"
    assert client.post(url, json={"amount": 300, "text": "Read this instead"}).content == b"mp3"
    fake = client.app.state.sarvam._sarvam
    assert fake.spoken == [(data["text"], "en-IN")] and not fake.asked
    join(client, "hi-IN")
    assert code(client.post(url, json={"amount": 300}), 404) == "not_found"
    assert len(fake.spoken) == 1


def test_a_check_expires_even_when_the_new_numbers_look_alike(build, monkeypatch):
    client = build()
    current = lambda: check(client, 300).json()["data"]["id"]
    first = current()
    client.post("/api/entries", json={"amount": 20, "item": "tea", "request_id": "cup"})
    second = current()
    income(client, 500)
    third = current()
    monkeypatch.setattr("app.guard.arrival", lambda: NOW.replace(day=27))
    assert len({first, second, third, current()}) == 4


def test_purchase_speech_uses_the_daily_limit_and_a_check_still_works(make, monkeypatch):
    monkeypatch.setattr("app.guard.arrival", lambda: NOW)
    fake = FakeSarvam()
    client = make(fake, recordings_per_day=1)
    join(client, "en-IN")
    income(client, 5000)  # so that each price has a sentence of its own
    assert client.post("/api/goal/check/speech", json={"amount": 100}).status_code == 200
    assert code(client.post("/api/goal/check/speech", json={"amount": 200}), 429) == "limit"
    assert check(client, 200).status_code == 200
    assert len(fake.spoken) == 1 and not fake.asked and not items(client)


def test_the_answer_stays_when_the_voice_fails(build):
    client = build()
    client.app.state.sarvam._sarvam.fail = True
    assert check(client, 4000, category="health").json()["data"]["text"]
    assert client.post("/api/goal/check/speech", json={"amount": 4000, "category": "health"}).status_code == 503
    assert not items(client)


@pytest.mark.parametrize("voice", [False, True])
def test_an_affordability_question_can_open_the_same_sheet(build, voice):
    from tests.calls import record
    client = build(ASKED)
    question = "₹4,000 के हेडफ़ोन ले लूँ?"
    client.app.state.sarvam._sarvam.heard = question
    result = (record(client) if voice else write(client, question)).json()["data"]
    assert result["purchase"] == {"thing": "headphones", "amount": 4000, "category": "home_items"}
    assert check(client, **result["purchase"]).json()["data"]["text"] == result["answer"]
    assert not items(client)


def test_other_turns_never_open_a_purchase_sheet(build):
    client = build(ASKED, done(CHAI))
    write(client, "Can I buy headphones for 4000?", "a")
    assert "purchase" not in write(client, "chai 40", "b").json()["data"]
