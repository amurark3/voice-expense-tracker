"""Can I buy this: a check that writes nothing, and the whole story of a goal on one fixed day."""
from datetime import datetime

import pytest

from app.gullak import standing
from app.rules import INDIA, Action
from tests.calls import code, join, usage, write
from tests.fakes import CHAI, FakeSarvam, ask, done, same, wish

NOW = datetime(2026, 12, 26, 12, 0, tzinfo=INDIA)  # six days left, with today
AUTO = dict(type="add", item="auto", amount=120, category="local_travel")
PHONES = dict(item="headphones", category="home_items")
TABLES = ("lists", "goals", "entries", "batches", "talks", "results", "usage", "spoken", "shown_names")


@pytest.fixture
def build(make, monkeypatch):
    """A client on the fixed day, with 6000 to last and 3000 of it to keep."""
    monkeypatch.setattr("app.guard.arrival", lambda: NOW)

    def with_replies(*replies, goal=True):
        client = make(FakeSarvam(replies=replies))
        join(client, "en-IN")
        if goal:
            sent = {"saving": 3000, "money": 6000, "request_id": "goal"}
            assert client.put("/api/goal", json=sent).status_code == 200
        return client
    return with_replies


def check(client, amount, **more):
    return client.post("/api/goal/check", json={"amount": amount, **more})


def savings(client):
    """What is left today and until the month ends, as the page reads it with the week."""
    goal = client.get("/api/week").json()["data"]["savings"]["goal"]
    return goal["today"]["left"], goal["until_end"]


def everything(client):
    with client.app.state.store._db() as db:
        return {table: sorted(str(dict(row)) for row in db.execute(f"SELECT * FROM {table}").fetchall()) for table in TABLES}


def test_the_story_the_page_tells(build):
    # Setting the goal took number 1.
    corrected = done(dict(type="change", entry_id=3, said_item="auto", amount=100))
    asked = wish("afford", price=4000, **PHONES)
    client = build(done(CHAI, AUTO), corrected, same(True), asked)
    assert savings(client) == (500, 3000)
    write(client, "chai 40, auto 120", "a")
    assert savings(client) == (340, 2840)
    assert write(client, "auto 120 nahi 100 tha", "b").json()["data"]["kind"] == "saved"
    assert savings(client) == (360, 2860)

    before = everything(client)
    phones = check(client, 4000, thing="headphones", category="home_items").json()["data"]
    assert (phones["takes"], phones["after"]["goal"], phones["kind"]) == (1140, 1860, "takes")
    cheap = check(client, 300, thing="headphones", category="home_items").json()["data"]
    assert (cheap["now"]["today"], cheap["after"]["today"], cheap["takes"]) == (360, 60, 0)
    assert everything(client) == before

    spoken = write(client, "₹4,000 के हेडफ़ोन ले लूँ?", "c").json()["data"]
    assert spoken["answer"] == phones["text"] == (
        "Not without breaking the piggy bank. That would take 1140 rupees out of it.")
    assert spoken["changes"] == [] and savings(client) == (360, 2860)

    bought = {"item": "headphones", "amount": 300, "category": "home_items", "request_id": "d", "date": "2026-12-26"}
    batch = client.post("/api/entries", json=bought).json()["data"]["batch_id"]
    assert savings(client) == (60, 2560)
    client.post(f"/api/batches/{batch}/undo")
    assert savings(client) == (360, 2860)


@pytest.mark.parametrize("price,kind,advice", [
    (1, "today", "goal_can"), (500, "today", "goal_can"), (500.5, "daily", "goal_can_but"), (2700, "daily", "goal_better_not"),
    (3000, "nothing", "goal_better_not"), (3000.01, "takes", "goal_cannot"), (6000, "takes", "goal_cannot"), (6001, "beyond", None)])
def test_what_comes_after_is_what_the_book_shows_once_it_is_bought(build, price, kind, advice):
    client = build()
    found = check(client, price, category="clothes_shopping").json()["data"]
    assert (found["kind"], found["advice"], found["price"]) == (kind, advice, price)
    assert found["now"] == {"today": 500, "tomorrow": 600, "until_end": 3000, "goal": 3000}
    assert found["too_much_by"] == (1 if price > 6000 else 0)
    sent = {"item": "shoes", "amount": price, "category": "clothes_shopping", "request_id": "s", "date": "2026-12-26"}
    client.post("/api/entries", json=sent)
    now = standing(*client.app.state.store.goal(1), NOW.date())
    assert found["after"] == {"today": max(0, now.left_today) / 100, "tomorrow": now.tomorrow / 100,
                              "until_end": max(0, now.room) / 100, "goal": now.safe / 100}


@pytest.mark.parametrize("more,advised", [
    ({}, False), ({"thing": "jacket"}, True), ({"thing": "Jacket", "category": "health"}, False), ({"thing": "insulin"}, False),
    ({"thing": "x", "category": "Goa trip"}, False), ({"category": "nonsense"}, False)])
def test_he_advises_only_where_he_knows_what_it_is(build, more, advised):
    client = build()
    client.app.state.store.apply(1, [
        Action("add", None, "jacket", 100, "clothes_shopping", NOW.date()),
        Action("add", None, "insulin", 100, "health", NOW.date())], "seed")
    found = check(client, 4000, **more).json()["data"]
    assert (found["advice"] is not None) is advised and found["kind"] == "takes"


def test_without_a_goal_it_says_what_the_voice_says(build):
    client = build(wish("afford", price=300, **PHONES), goal=False)
    found = check(client, 300).json()["data"]
    assert (found["kind"], found["now"], found["after"]) == ("no_goal", None, None)
    assert found["text"] == write(client, "can I buy headphones for 300").json()["data"]["answer"]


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
    assert text == "After that, 200 rupees are left for today."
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
    assert reply["kind"] == "answered" and "200 rupees are left for today" in reply["answer"] and items(client) == []


def test_should_i_buy_it_saves_nothing_even_when_the_model_adds_it(build):
    client = build(ASKED, BOUGHT, {"paid": 0.1}, BOUGHT, ask("Did you buy them?"))
    write(client, "headphones for 4000, can I buy them", "a")
    assert write(client, "should I buy it for 300?", "b").json()["data"]["question"] == "Did you buy them?"
    assert items(client) == []


def test_i_bought_it_is_one_expense_and_the_model_knows_what_it_is(build):
    client = build(ASKED, BOUGHT, {"paid": 0.95})
    write(client, "headphones for 4000, can I buy them", "a")
    assert len(write(client, "I bought it for 300", "b").json()["data"]["changes"]) == 1
    assert items(client) == [("headphones", 300)] and savings(client) == (200, 2700)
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


def start(client, request, **more):
    return client.put("/api/goal", json={"saving": 3000, "money": 6000, "request_id": request, **more})


def test_starting_afresh_counts_from_now_even_with_the_same_money(build):
    client = build(done(CHAI, AUTO))
    write(client, "chai 40, auto 120", "a")
    assert start(client, "same").json()["data"]["batch_id"] is None and savings(client) == (340, 2840)
    batch = start(client, "new", fresh=True).json()["data"]["batch_id"]
    assert batch and savings(client) == (500, 3000)
    # A retry starts nothing a second time.
    assert start(client, "new", fresh=True).json()["data"]["batch_id"] == batch
    client.post(f"/api/batches/{batch}/undo")
    assert savings(client) == (340, 2840)


def test_starting_afresh_needs_the_money(build):
    client = build()
    assert client.put("/api/goal", json={"saving": 2000, "request_id": "x", "fresh": True}).status_code == 422
    assert savings(client) == (500, 3000)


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
    start(client, "reset", fresh=True)
    third = current()
    monkeypatch.setattr("app.guard.arrival", lambda: NOW.replace(day=27))
    assert len({first, second, third, current()}) == 4


def test_purchase_speech_uses_the_daily_limit_and_a_check_still_works(make, monkeypatch):
    monkeypatch.setattr("app.guard.arrival", lambda: NOW)
    fake = FakeSarvam()
    client = make(fake, recordings_per_day=1)
    join(client, "en-IN")
    start(client, "goal")
    assert client.post("/api/goal/check/speech", json={"amount": 100}).status_code == 200
    assert code(client.post("/api/goal/check/speech", json={"amount": 200}), 429) == "limit"
    assert check(client, 200).json()["data"]["after"]["today"] == 300
    assert len(fake.spoken) == 1 and not fake.asked and not items(client)


@pytest.mark.parametrize("category", ["health", "school_tuition", "rent_society"])
def test_essentials_get_the_numbers_even_if_the_voice_fails(build, category):
    client = build()
    client.app.state.sarvam._sarvam.fail = True
    data = check(client, 4000, category=category).json()["data"]
    assert data["advice"] is None and data["text"] == "After that, 2000 rupees of your savings are still safe."
    assert client.post("/api/goal/check/speech", json={"amount": 4000, "category": category}).status_code == 503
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
