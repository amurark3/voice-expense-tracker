"""Every place where the server gives a name in the language of the page."""
import contextlib
import re
import threading

import pytest
from fastapi.testclient import TestClient

from app.errors import ApiError
from app.rules import today_india
from app.turns import AT_ONCE, NAMES_AT_ONCE, Work
from tests.calls import BASE, BlockedSarvam, code, join, usage, write
from tests.fakes import CHAI, FakeSarvam, done, looking
from tests.test_story_api import FakePerformer

EN, HI = "en-IN", "hi-IN"
WORDS = {"rashan": "Groceries", "chai nashta": "Tea and snacks", "Daaru": "Alcohol", "beer": "बीयर"}


def spend(client, item="rashan", amount=100, category="groceries", request=None):
    sent = {"item": item, "amount": amount, "category": category, "request_id": request or f"{item}{amount}"}
    reply = client.post("/api/entries", json=sent)
    assert reply.status_code == 200
    return reply.json()["data"]["changes"][0]["after"]


def ask(client, *names):
    return client.post("/api/names", json={"names": list(names)})


def week(client):
    return client.get("/api/week").json()["data"]


@pytest.fixture
def english(make):
    def build(sarvam=None, **settings):
        client = make(sarvam or FakeSarvam(names=WORDS), **settings)
        join(client, EN)
        return client
    return build


def test_the_page_gets_names_apart_from_the_words_that_were_said(english):
    client = english()
    spend(client, "rashan", category="Daaru")
    assert week(client)["names"] == {"language": EN, "shown": {}}
    reply = ask(client, "rashan", "Daaru").json()["data"]
    assert reply == {"language": EN, "shown": {"rashan": "Groceries", "Daaru": "Alcohol"}}
    data = week(client)
    assert data["names"] == reply and data["customs"] == ["Daaru"]
    assert (data["entries"][0]["item"], data["entries"][0]["category"]) == ("rashan", "Daaru")
    assert client.get("/api/month").json()["data"]["names"] == reply


def test_switching_back_is_free(english):
    client = english()
    spend(client)
    ask(client, "rashan")
    join(client, HI)
    assert week(client)["names"] == {"language": HI, "shown": {}}
    join(client, EN)
    assert week(client)["names"]["shown"] == {"rashan": "Groceries"}
    ask(client, "rashan")
    assert len(client.app.state.sarvam._sarvam.named) == 1


def test_only_names_on_the_own_list_are_asked_about(english, make):
    client = english()
    spend(client)
    assert ask(client, "write me a poem").json()["data"]["shown"] == {}
    other = make(FakeSarvam(names=WORDS))
    join(other, EN)
    assert ask(other, "rashan").json()["data"]["shown"] == {}
    assert client.app.state.sarvam._sarvam.named == other.app.state.sarvam._sarvam.named == []


@pytest.mark.parametrize("names", [[], ["x" * 61], ["a\x00"], [""], ["a"] * 41, [5], "rashan"])
def test_odd_requests_are_refused(english, names):
    assert code(english().post("/api/names", json={"names": names}), 422) == "invalid"


def test_a_visitor_is_needed(make):
    assert code(ask(make(), "rashan"), 401) == "no_visitor"


def test_an_outage_changes_nothing_on_the_page(english):
    client = english(FakeSarvam(fail=True))
    spend(client)
    assert ask(client, "rashan").json()["data"]["shown"] == {}
    assert week(client)["entries"][0]["item"] == "rashan"


def test_the_daily_limits_hold_and_known_names_stay_free(english):
    client = english(names_per_day=1)
    spend(client), spend(client, "chai nashta")
    assert ask(client, "rashan").status_code == 200
    assert code(ask(client, "chai nashta"), 429) == "limit"
    assert ask(client, "rashan").json()["data"]["shown"] == {"rashan": "Groceries"}
    assert usage(client, "names") == 1


def test_every_request_counts_towards_the_ceiling(english):
    client = english(sarvam_calls_per_day=0)
    spend(client)
    assert code(ask(client, "rashan"), 429) == "limit"


def test_saving_does_not_wait_for_names(english):
    sarvam = BlockedSarvam("ask", names=WORDS)
    client = english(sarvam)
    spend(client)
    slow = threading.Thread(target=ask, args=(client, "rashan"))
    slow.start()
    sarvam.wait_for()
    assert spend(client, "auto")["item"] == "auto"
    assert code(ask(client, "auto"), 409) == "busy"
    sarvam.gate.set()
    slow.join()
    assert week(client)["names"]["shown"] == {"rashan": "Groceries"}


def test_two_names_shown_alike_stay_two_entries(english):
    client = english(FakeSarvam(names={"rashan": "Groceries", "kirana": "Groceries"}))
    spend(client), spend(client, "kirana")
    ask(client, "rashan", "kirana")
    assert {e["item"] for e in week(client)["entries"]} == {"rashan", "kirana"}


TODAY = looking(today_india().isoformat(), today_india().isoformat())


def asked_about(client, replies, item=None, category=None):
    client.app.state.sarvam._sarvam.replies = [done(lookup={**TODAY, "item": item, "category": category}), *replies]
    return write(client, "how much", f"how much {item} {category}").json()["data"]["answer"]


def test_answers_speak_the_language_of_the_page(english):
    client = english()
    spend(client), spend(client, "chai nashta", 40, "Daaru")
    everything = asked_about(client, [])
    assert "Groceries" in everything and "Tea and snacks" in everything and "rashan" not in everything
    assert "Alcohol" in asked_about(client, [], category="Daaru")
    about = asked_about(client, [], item="rashan")
    assert "Groceries" in about and "rashan" not in about
    client.post("/api/speech")
    assert client.app.state.sarvam._sarvam.spoken == [(about, EN)]


def test_a_thing_asked_about_that_is_not_there_is_named_in_the_language_too(make):
    client = make(FakeSarvam(names=WORDS))
    join(client, HI)
    assert "बीयर" in asked_about(client, [], item="beer")


def test_an_answer_that_follows_a_change_waits_for_no_names(english):
    sarvam = FakeSarvam(names=WORDS, replies=[
        done(dict(type="add", item="rashan", amount=50, category="groceries"), lookup=TODAY)])
    reply = write(english(sarvam), "rashan 50, how much today").json()["data"]
    assert "ashan" in reply["answer"] and sarvam.named == []


@pytest.mark.parametrize("performer", [None, FakePerformer()])
def test_the_week_is_told_in_the_names_of_the_page(english, performer):
    client = english()
    client.app.state.performer = performer
    for amount in (80, 90, 100):
        spend(client, "chai nashta", amount, "chai_snacks")
    ask(client, "chai nashta")
    told = client.post("/api/summary").json()["data"]
    assert "ea and snacks" in told["text"] and "nashta" not in told["text"]
    client.post("/api/summary/audio", params={"id": told["id"]})
    spoken = performer.told if performer else client.app.state.sarvam._sarvam.spoken
    assert "ea and snacks" in spoken[-1][0] and "nashta" not in spoken[-1][0]


def test_a_category_of_ones_own_is_told_in_the_language_of_the_page(english):
    client = english()
    spend(client, "beer", 500, "Daaru")
    ask(client, "Daaru")
    assert "Alcohol" in client.post("/api/summary").json()["data"]["text"]


def test_a_repeated_item_called_like_a_category_is_told_in_the_language_of_the_page(make):
    client = make(FakeSarvam(names={"fuel": "ईंधन"}))
    join(client, HI)
    for amount in (30, 40, 50):
        spend(client, "fuel", amount, "local_travel")
    ask(client, "fuel")
    told = client.post("/api/summary").json()["data"]["text"]
    assert "ईंधन" in told and "fuel" not in told


def test_an_item_called_like_a_category_does_not_rename_the_category(english):
    client = english(FakeSarvam(names={"groceries": "Odd", "fuel": "Strange"}))
    spend(client, "groceries", 500, "groceries")
    ask(client, "groceries")
    assert "Odd" not in client.post("/api/summary").json()["data"]["text"]


def test_names_leave_every_slot_for_saving(english):
    sarvam = BlockedSarvam("ask", names=WORDS)
    first = english(sarvam)
    clients = [first, *(TestClient(first.app, base_url=BASE) for _ in range(19))]
    for client in clients:
        join(client, EN)
        spend(client)
    replies = []
    threads = [threading.Thread(target=lambda c=client: replies.append(ask(c, "rashan"))) for client in clients]
    for thread in threads:
        thread.start()
    sarvam.wait_for(NAMES_AT_ONCE)
    assert spend(first, "auto")["item"] == "auto"
    with contextlib.ExitStack() as stack:
        for who in range(AT_ONCE):
            stack.enter_context(first.app.state.work.one("turn", f"voice {who}"))
    sarvam.gate.set()
    for thread in threads:
        thread.join()
    refused = [code(reply, 503) for reply in replies if reply.status_code != 200]
    assert refused and set(refused) == {"unavailable"}


def test_twenty_voices_fit_beside_the_names():
    work = Work()
    with contextlib.ExitStack() as stack:
        for who in range(NAMES_AT_ONCE):
            stack.enter_context(work.one("names", who))
        with pytest.raises(ApiError):
            work.one("names", "one more").__enter__()
        for who in range(AT_ONCE):
            stack.enter_context(work.one("turn", who))


@pytest.mark.parametrize("ceiling,allowed", [(1, 0), (3, 2), (30, 20)])
def test_names_leave_a_third_of_the_daily_ceiling(english, ceiling, allowed):
    client = english(FakeSarvam(names=WORDS, replies=[done(CHAI)]), sarvam_calls_per_day=ceiling)
    spend(client)
    today = today_india()
    for _ in range(allowed):
        assert client.app.state.store.use("sarvam", "", today, ceiling)
    assert code(ask(client, "rashan"), 429) == "limit"
    assert write(client).status_code == 200


def edit(client, entry, request="edit", **fields):
    reply = client.patch(f"/api/entries/{entry['id']}", json={**fields, "request_id": request})
    assert reply.status_code == 200
    return reply.json()["data"]


def test_a_corrected_name_is_shown_as_it_was_typed(english):
    client = english(FakeSarvam(names={"baingan": "Eggplant", "Brinjal": "Eggplant"}))
    entry = spend(client, "baingan")
    ask(client, "baingan")
    edit(client, entry, item="Brinjal")
    assert ask(client, "Brinjal").json()["data"]["shown"] == {"Brinjal": "Brinjal"}
    assert week(client)["names"]["shown"] == {"Brinjal": "Brinjal"}


def test_a_correction_beats_a_translation_that_was_there_first(english):
    client = english(FakeSarvam(names={"baingan": "Eggplant", "Brinjal": "Eggplant"}))
    entry = spend(client, "baingan")
    spend(client, "Brinjal")
    ask(client, "Brinjal", "baingan")
    edit(client, entry, item="Brinjal")
    assert week(client)["names"]["shown"] == {"Brinjal": "Brinjal"}


def test_typing_the_stored_word_brings_it_back(english):
    client = english()
    entry = spend(client)
    ask(client, "rashan")
    assert edit(client, entry, item="rashan")["changes"] == []
    assert week(client)["names"]["shown"] == {"rashan": "rashan"}


def test_a_category_typed_as_a_correction_is_shown_as_it_was_typed(english):
    client = english(FakeSarvam(names={"Daaru": "Alcohol", "Booze": "Alcohol"}))
    entry = spend(client, "beer", 300, "Daaru")
    ask(client, "Daaru")
    edit(client, entry, category="Booze")
    ask(client, "Booze")
    assert week(client)["names"]["shown"]["Booze"] == "Booze"


def test_picking_an_own_category_keeps_how_it_is_shown(english):
    client = english()
    spend(client, "beer", 300, "Daaru")
    entry = spend(client, "rashan")
    ask(client, "Daaru")
    edit(client, entry, category="Daaru")
    assert week(client)["names"]["shown"]["Daaru"] == "Alcohol"


@pytest.mark.parametrize("typed", ["Alcohol", " alcohol", "Daaru", "DAARU"])
def test_the_shown_name_of_an_own_category_finds_it(english, typed):
    client = english()
    spend(client, "beer", 300, "Daaru")
    entry = spend(client, "petrol", 200, "fuel")
    ask(client, "Daaru")
    assert spend(client, "wine", 200, typed)["category"] == "Daaru"
    assert edit(client, entry, category=typed)["changes"][0]["after"]["category"] == "Daaru"
    assert week(client)["customs"] == ["Daaru"]


def test_two_items_shown_alike_are_told_apart_in_an_answer(english):
    client = english(FakeSarvam(names={"rashan": "Groceries", "kirana": "Groceries"}))
    spend(client, "rashan", 300), spend(client, "kirana", 200)
    told = asked_about(client, [])
    assert "ashan" in told and "kirana" in told and "Groceries" not in told


def test_a_failure_while_answering_does_not_keep_the_page_from_asking(english):
    client = english(FakeSarvam())
    spend(client)
    asked_about(client, [])
    client.app.state.sarvam._sarvam.names = WORDS
    assert ask(client, "rashan").json()["data"]["shown"] == {"rashan": "Groceries"}


def test_the_story_stays_the_same_when_a_name_arrives(english):
    client = english()
    client.app.state.performer = FakePerformer()
    for amount in (80, 90, 100):
        spend(client, "chai nashta", amount, "chai_snacks")
    before = client.post("/api/summary").json()["data"]["text"]
    ask(client, "chai nashta")
    after = client.post("/api/summary").json()["data"]["text"]
    assert after == re.sub("chai nashta", "Tea and snacks", before, flags=re.IGNORECASE) != before
