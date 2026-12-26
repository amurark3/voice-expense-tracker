"""The gullak in the weekly story: one line in place of another, no advice in a hard week, and still a short clip."""
from datetime import date, timedelta

import pytest

from app.gullak import Goal
from app.gullak_story import gullak_line, with_shown_name
from app.i18n import LANGUAGES
from app.story import script, shown, was_hard, write_story
from app.summary import week_facts, write_summary
from app.wording import units
from tests.test_goal_page import put, spend
from tests.test_story import every_story
from tests.test_story_api import FakePerformer, read, visit  # noqa: F401
from tests.test_story_length import MOST_FOR_EXTREMES, MOST_SECONDS, NAMES, TREATS, seconds
from tests.test_summary import entry

TODAY = date(2026, 12, 25)  # a Friday
DAILY = [entry("samosa", 30, ago=n) for n in range(5)]
FUEL = [entry("petrol", 1200, "fuel")]
HARD = [entry("bill", 4000, "health")]


def state(spent=1000, first=date(2026, 12, 1), last=date(2026, 12, 31), money=10_000, saving=2000):
    return Goal(first, last, money * 100, saving * 100), {first: spent * 100}


def line(entries, goal=None, today=TODAY, is_hard=False):
    return gullak_line(goal or state(), entries, today, is_hard)


def test_without_a_goal_the_story_is_as_before():
    assert gullak_line(None, DAILY, TODAY, False) is None
    facts = week_facts(DAILY, TODAY)
    assert write_story(facts, "en-IN", gullak=None) == write_story(facts, "en-IN")


def test_a_daily_treat_is_the_cut():
    told = line(DAILY + FUEL)
    # Six days are left after today.
    assert (told.part, told.names, told.numbers) == ("gullak_daily", {"item": "samosa"}, {"amount": "1600", "extra": "180"})


@pytest.mark.parametrize("entries,item,extra", [
    ([entry("pizza", 300), entry("chai", 20)], "pizza", "300"), (DAILY[:4], "samosa", "30"),
    ([*DAILY[:3], entry("pizza", 300)], "samosa", "30")])
def test_other_treats_are_cut_once(entries, item, extra):
    told = line(entries)
    assert (told.part, told.names["item"], told.numbers["extra"]) == ("gullak_once", item, extra)


@pytest.mark.parametrize("spent,part,extra", [
    (1000, "gullak_daily", "180"), (8000, "gullak_daily", "180"), (8600, "gullak_daily_back", "180"), (8050, "gullak_daily_back", "50")])
def test_money_goes_back_into_the_gullak_only_once_it_was_cut_into(spent, part, extra):
    told = line(DAILY, state(spent))
    assert (told.part, told.numbers["extra"]) == (part, extra)


@pytest.mark.parametrize("entries", [
    FUEL, [entry("auto to the hospital", 200, "local_travel", n) for n in range(5)], [entry("haircut", 200, "personal_care")],
    [entry("x" * 31, 100)], [entry("<>", 100)], [entry("samosa", 100, ago=7)]])
def test_nothing_else_is_ever_named(entries):
    assert line(entries).part == "gullak_holds"


def test_a_hard_week_has_no_advice_and_no_joy():
    assert line(DAILY + HARD, is_hard=True).part == "gullak_holds"
    after = date(2027, 1, 2)
    assert line(DAILY, today=after).part == "gullak_reached" and line(DAILY, today=after, is_hard=True).part == "gullak_reached_gentle"
    facts = week_facts(DAILY + HARD, TODAY)
    assert was_hard(facts)
    for language in LANGUAGES:
        for part in ("gullak_new", "gullak_holds", "gullak_partly", "gullak_reached_gentle"):
            assert not [one for one in script(language)[part] if set("<>[]!") & set(one)], (language, part)


def test_when_the_money_ran_out_he_says_only_what_is_there():
    assert line(DAILY, state(9000)).numbers["amount"] == "1000"
    assert line(DAILY, state(10_000)) is None and line(DAILY, state(12_000), today=date(2027, 1, 1)) is None


def test_the_first_day_the_last_day_and_after():
    assert line(DAILY, state(0, first=TODAY)).part == "gullak_new"
    assert line(DAILY, today=date(2026, 12, 31)).part == "gullak_holds"
    partly = line(DAILY, state(8600), today=date(2027, 1, 7))
    assert (partly.part, partly.numbers) == ("gullak_partly", {"amount": "1400", "saving": "2000"})
    assert line(DAILY, today=date(2027, 1, 8)) is None


@pytest.mark.parametrize("language", LANGUAGES)
def test_the_line_takes_the_place_of_another(language):
    entries = DAILY + FUEL + [entry("old", 2075, "fuel", 7)]
    for told in every_story(entries, language, line(entries)):
        assert "1600" in told and "180" in told and "samosa" in told
        assert "725" not in told  # the comparison with last week
        assert not told.endswith(script(language)["closing"][3])  # one lesson is enough


def weeks(language, long):
    name = NAMES[language][:30] if long else TREATS[language]
    treats = [entry(name, 1125 if long else 45, ago=n) for n in range(5)]
    goal = state(120_000, money=950_000, saving=98_765) if long else state()
    for entries in (treats + FUEL, FUEL, FUEL + HARD):
        for today, first in ((TODAY, date(2026, 12, 1)), (TODAY, TODAY)):
            yield entries, gullak_line((Goal(first, goal[0].last, goal[0].money, goal[0].saving), {first: goal[1][goal[0].first]}),
                                       entries, today, HARD[0] in entries)
    cut_into = goal[0], {goal[0].first: goal[0].money - goal[0].saving + 45_000}
    for entries in (treats + FUEL, treats[:4]):
        yield entries, gullak_line(cut_into, entries, TODAY, False)
    ended = date(2026, 12, 31) + timedelta(1)
    for spent in (goal[1][goal[0].first], goal[0].money // 100 - 50 if not long else goal[0].money // 100 - 50_000):
        yield FUEL, gullak_line((goal[0], {goal[0].first: spent if spent > 200_000 else spent * 100}), [], ended, False)


@pytest.mark.parametrize("language", LANGUAGES)
@pytest.mark.parametrize("long", [False, True])
def test_the_clip_stays_short(language, long):
    told = [one for entries, gullak in weeks(language, long) if gullak for one in every_story(entries, language, gullak)]
    longest = max(told, key=lambda one: seconds(one, language))
    assert seconds(longest, language) <= (MOST_FOR_EXTREMES if long else MOST_SECONDS), longest
    assert all(units(one) <= 490 for one in told)


def test_the_name_is_shown_in_the_language_of_the_page():
    told = with_shown_name(line(DAILY), {"samosa": "समोसा"})
    assert told.names == {"item": "समोसा"} and with_shown_name(None, {}) is None
    assert with_shown_name(line(DAILY), {"samosa": "<>"}).names == {"item": "samosa"}


def test_the_plain_summary_has_it_in_place_of_the_tip():
    facts = week_facts(DAILY + FUEL, TODAY)
    told = write_summary(facts, "en-IN", gullak="In your piggy bank there are 640 rupees.")
    assert told.endswith("In your piggy bank there are 640 rupees.") and "One less next week" not in told


@pytest.mark.parametrize("performer", [None, FakePerformer()])
def test_the_story_and_the_summary_tell_of_it(visit, performer):  # noqa: F811
    client = visit(performer)
    assert read(client) is None
    spend(client, 340)
    before = read(client)["text"]
    assert "गुल्लक" not in before
    batch = put(client).json()["data"]["batch_id"]
    text = read(client)["text"]
    assert "गुल्लक" in text and not set("<>[]{}") & set(text)
    assert shown(text) == text
    client.post(f"/api/batches/{batch}/undo")
    assert read(client)["text"] == before


def test_the_story_names_the_cut_in_the_language_of_the_page(visit):  # noqa: F811
    client = visit(FakePerformer())
    spend_on(client, "samosa", 30)
    client.app.state.store.save_names(1, "hi-IN", {"samosa": "समोसा"}, 1)
    put(client)
    goal, _ = client.app.state.store.goal(1)
    with client.app.state.store._db(write=True) as db:  # as if it had been set yesterday
        db.execute("UPDATE goals SET first_day=?", ((goal.first - timedelta(1)).isoformat(),))
    text = read(client)["text"]
    if goal.first < goal.last:  # nothing can be cut on the last day
        assert "समोसा" in text and "samosa" not in text


def spend_on(client, item, amount):
    sent = {"item": item, "amount": amount, "category": "chai_snacks", "request_id": item}
    assert client.post("/api/entries", json=sent).status_code == 200


@pytest.mark.parametrize("language,protect", [
    ("en-IN", "safe"), ("hi-IN", "बच"), ("bn-IN", "বাঁচ"), ("mr-IN", "वाच"), ("gu-IN", "બચ"),
    ("pa-IN", "ਬਚ"), ("od-IN", "ବଞ୍ଚ"), ("ta-IN", "மிச்ச"), ("te-IN", "మిగు"),
    ("kn-IN", "ಉಳಿ"), ("ml-IN", "മിച്ച")])
def test_skipping_protects_what_is_left(language, protect):
    daily = [entry("samosa", 40, ago=n) for n in range(5)]
    for bought, extra in [(daily, "240"), (daily[:1], "40")]:
        told = line(bought, state(8600))
        assert told.numbers == {"amount": "1400", "extra": extra}
        for words in script(language)[told.part]:
            assert protect in words, words
        assert line(bought, state(9990)).numbers == {"amount": "10", "extra": "10"}
