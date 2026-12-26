"""Expenses for any past day, however it was said."""
from datetime import date

import pytest

from app.interpret import interpret
from app.speech import days_said
from app.store import Entry
from tests.calls import join
from tests.fakes import FakeSarvam, ask, done, same

TODAY = date(2026, 12, 25)  # a Friday


def petrol(*days, text, today=TODAY):
    """The model replies with each of these days in turn."""
    replies = [done(dict(type="add", item="petrol", amount=500, category="fuel", date=day)) for day in days]
    sarvam = FakeSarvam(replies=replies)
    result = interpret(sarvam, text, "hi-IN", [], [], {}, [], today)
    assert sarvam.replies == [] and result.question is None
    return sarvam, result.actions[0].day.isoformat()


@pytest.mark.parametrize("text,day", [
    ("pichhle somvaar petrol 500", "2026-12-21"), ("parson petrol 500", "2026-12-23"), ("परसों petrol 500", "2026-12-23"),
    ("do din pehle petrol 500", "2026-12-23"), ("last Friday petrol 500", "2026-12-18"),
    ("போன திங்கள் petrol 500", "2026-12-21"), ("গত সোমবার petrol 500", "2026-12-21")])
def test_a_day_said_in_words_is_saved_at_once(text, day):
    sarvam, saved = petrol(day, text=text)
    assert saved == day and len(sarvam.asked) == 1


@pytest.mark.parametrize("text,day", [
    ("20 December ko petrol 500", "2026-12-20"), ("petrol 500 on the 3rd", "2026-12-03"),
    ("28 तारीख को petrol 500", "2026-11-28"), ("5 march ko petrol 500", "2026-03-05"),
    ("3 டிசம்பர் petrol 500", "2026-12-03"), ("26 December 2025 ko petrol 500", "2025-12-26"),
    ("2019 mein 4 july ko petrol 500", "2019-07-04"), ("das November ko petrol 500", "2026-11-10"),
    ("pichhle saal Diwali pe petrol 500", "2025-10-20")])
def test_an_older_date_is_saved_without_a_question(text, day):
    assert petrol(day, day, text=text)[1] == day


def test_a_year_nobody_said_is_looked_at_again():
    sarvam, saved = petrol("2025-12-20", "2026-12-20", text="20 December ko petrol 500")
    assert saved == "2026-12-20"
    assert "latest past one" in sarvam.asked[1][-1]["content"]


def test_a_date_later_in_the_year_is_last_years():
    days = "2027-12-20", "2026-12-20", "2026-12-20"
    sarvam, saved = petrol(*days, text="20 December ko petrol 500", today=date(2027, 1, 5))
    assert saved == "2026-12-20" and "future date" in sarvam.asked[1][-1]["content"]


def test_the_model_is_given_each_past_weekday_once():
    system = petrol("2026-12-23", text="parson petrol 500")[0].asked[0][0]["content"]
    for line in ("last Thursday: 2026-12-24", "last Wednesday, the day before yesterday: 2026-12-23",
                 "last Monday: 2026-12-21", "last Friday: 2026-12-18"):
        assert line in system
    assert '"parson"' in system and "latest" in system


@pytest.mark.parametrize("word", [
    "parson", "परसों", "পরশু", "முந்தாநாள்", "మొన్న", "परवा", "પરમદિવસે", "ಮೊನ್ನೆ", "മിനിഞ്ഞാന്ന്", "ਪਰਸੋਂ", "ପଅରଦିନ"])
def test_the_day_before_yesterday_picks_an_entry(word):
    assert days_said([f"{word} auto"], TODAY) == {date(2026, 12, 23)}
    autos = [Entry(n, 1, "auto", n * 1000, "local_travel", date(2026, 12, day), False, 1) for n, day in ((1, 23), (2, 25))]
    for entry_id, saved in ((1, True), (2, False)):
        delete = done(dict(type="delete", entry_id=entry_id, said_item="auto"))
        replies = [delete, same(True), *([] if saved else [ask("कौन सा?")])]
        result = interpret(FakeSarvam(replies=replies), f"{word} auto हटा दो", "hi-IN", autos, [], {}, [], TODAY)
        assert bool(result.actions) is saved


def test_the_day_before_yesterday_is_not_yesterday():
    assert days_said(["day before yesterday auto"], TODAY) == {date(2026, 12, 23)}


@pytest.mark.parametrize("day", ["2026-12-01", "2025-02-28", "2019-07-04"])
def test_a_form_takes_any_past_day(make, day):
    client = make()
    join(client)
    body = {"request_id": "a", "item": "petrol", "amount": 500, "date": day}
    assert client.post("/api/entries", json=body).json()["data"]["changes"][0]["after"]["date"] == day


def test_a_typed_sentence_takes_any_past_day(make):
    old = done(dict(type="add", item="petrol", amount=500, category="fuel", date="2025-03-05"))
    client = make(FakeSarvam(replies=[old, old]))
    join(client)
    body = {"text": "5 march 2025 petrol 500", "request_id": "a"}
    assert client.post("/api/sentences", json=body).json()["data"]["changes"][0]["after"]["date"] == "2025-03-05"
