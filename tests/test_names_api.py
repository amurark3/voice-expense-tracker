"""Every place where the server gives a name in the language of the page."""
import threading

import pytest

from app.rules import today_india
from tests.calls import BlockedSarvam, code, join, usage, write
from tests.fakes import FakeSarvam, done, looking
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
    for amount in (60, 70, 80):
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
