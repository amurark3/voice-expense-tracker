from datetime import date, timedelta

import pytest

from app.answers import answer
from app.i18n import LANGUAGES, strings
from app.interpret import Lookup
from app.period import period
from app.rules import Action
from app.store import Store
from tests.fakes import FakeSarvam

TODAY = date(2026, 12, 25)  # a Friday
YESTERDAY = TODAY - timedelta(1)
EN = strings("en-IN")


def spent(item, rupees, category="chai_snacks", ago=0):
    return Action("add", None, item, round(rupees * 100), category, TODAY - timedelta(ago))


@pytest.fixture
def store(tmp_path):
    return Store(str(tmp_path / "t.db"))


@pytest.fixture
def mine(store):
    list_id = store.create_visitor("en-IN")[1]
    store.apply(list_id, [
        spent("chai", 40), spent("Auto to station", 150, "local_travel", 1), spent("chai", 20, ago=1),
        spent("samosa", 30, ago=1), spent("AUTO", 90, "local_travel", 2), spent("auto toy", 500, "home_items", 2)],
        "seed")
    return list_id


def ask_about(store, list_id, start=YESTERDAY, end=YESTERDAY, category=None, item=None,
              reply="no numbers", language="en-IN", sarvam=None):
    sarvam = sarvam or FakeSarvam(replies=[reply])
    return answer(sarvam, store, list_id, Lookup(start, end, category, item), language, TODAY)


def test_yesterday_covers_only_yesterday(store, mine):
    assert ask_about(store, mine) == (
        "Yesterday everything came to 200 rupees. "
        "The biggest were Auto to station, 150 rupees, and samosa, 30 rupees.")


def test_one_item_is_not_called_the_biggest(store, mine):
    assert ask_about(store, mine, TODAY, TODAY) == "Today everything came to 40 rupees. It all went on chai."


def test_item_match_ignores_case_and_finds_part_of_a_name(store, mine):
    text = ask_about(store, mine, date(2026, 12, 21), TODAY, item="auto")
    assert text == "This week you spent 740 rupees on auto. That was 3 times."


def test_category_and_item_combine(store, mine):
    text = ask_about(store, mine, date(2026, 12, 21), TODAY, "local_travel", "auto")
    assert "240 rupees" in text and "auto" in text and EN["cat_local_travel"] in text


def test_same_letter_typed_two_ways_still_matches(store, mine):
    store.apply(mine, [spent("प्याज\u093c", 60)], "nukta")
    assert "60 rupees" in ask_about(store, mine, TODAY, TODAY, item="प्या\u095b")


def test_nothing_found_does_not_ask_the_model(store, mine):
    sarvam = FakeSarvam()
    assert ask_about(store, mine, item="petrol", sarvam=sarvam) == "I see nothing for petrol yesterday."
    assert ask_about(store, mine, date(2026, 11, 1), date(2026, 11, 30), sarvam=sarvam) == (
        "I see no expenses at all last month.")
    assert sarvam.asked == []


def test_only_own_entries_count(store, mine):
    other = store.create_visitor("en-IN")[1]
    store.apply(other, [spent("chai", 999, ago=1)], "theirs")
    assert "200" in ask_about(store, mine) and "999" in ask_about(store, other)


def test_more_than_500_entries_are_all_counted(store, mine):
    many = store.create_visitor("en-IN")[1]
    store.apply(many, [spent("chai", 10) for _ in range(600)], "many")
    assert "6000 rupees" in ask_about(store, many, TODAY, TODAY)


def test_a_faithful_reply_is_used(store, mine):
    good = "Yesterday everything came to ₹200, with Auto to station at 150 and samosa at 30."
    assert ask_about(store, mine, reply=good) == good


@pytest.mark.parametrize("reply", [
    "Yesterday, everything: you spent 9999 rupees.",
    "Yesterday, everything: you spent 200 rupees, 45 on chai.",
    "Yesterday, everything: auto was 150 rupees.",  # total missing
    "Yesterday, everything: you spent 150 rupees, 200 of it on auto.",  # right numbers, swapped
    "Yesterday, everything: you spent 200 rupees, 30 on auto.",  # someone else's number
    "Yesterday, everything: you spent about two hundred rupees.",
    "Yesterday, everything: you spent 200 rupees, one hundred on auto.",
    "Yesterday, everything: you spent 200 rupees, ಐನೂರು on auto.",
    "Yesterday, everything: you spent 200 hundred rupees.",
    "Yesterday, everything: you spent 200% more.",
    "Everything: you spent 200 rupees.",  # no period
    "Last week, everything: you spent 200 rupees.",
    "On 2026-12-24, yesterday, everything: you spent 200 rupees.",
    "Yesterday you spent 200 rupees.",  # does not say it is everything
    "**Yesterday** everything: you spent 200 rupees.",
    "Yesterday, everything: you spent 200 rupees. " + "Well done. " * 40, "", None])
def test_an_unfaithful_reply_uses_the_template(store, mine, reply):
    assert ask_about(store, mine, reply=reply).startswith("Yesterday everything came to 200 rupees. The biggest")


def test_sarvam_down_uses_the_template(store, mine):
    assert ask_about(store, mine, sarvam=FakeSarvam(fail=True)).startswith("Yesterday everything came to 200 rupees.")


WEEK = dict(start=date(2026, 12, 21), end=TODAY)
TRAVEL = EN["cat_local_travel"]


@pytest.mark.parametrize("filters,reply,expected", [
    (dict(item="auto"), "This week you spent 740 rupees.", "740 rupees on auto."),
    (dict(item="auto"), "This week everything came to 740 rupees.", "740 rupees on auto."),
    (dict(category="local_travel"), "This week you spent 240 rupees.", f"240 rupees on {TRAVEL}."),
    (dict(category="local_travel", item="auto"), "This week auto was 240 rupees.", f"on auto ({TRAVEL})."),
    (dict(category="local_travel", item="auto"), f"This week {TRAVEL} was 240 rupees.", f"on auto ({TRAVEL})."),
    (dict(category="local_travel", item="station"), f"This week {TRAVEL} was 150 rupees.", f"on station ({TRAVEL}).")])
def test_a_filtered_answer_must_say_what_it_covers(store, mine, filters, reply, expected):
    assert expected in ask_about(store, mine, **WEEK, **filters, reply=reply)


@pytest.mark.parametrize("filters,reply", [
    (dict(item="auto"), "This week Auto took 740 rupees."),
    (dict(category="local_travel"), f"This week {TRAVEL} took 240 rupees."),
    (dict(category="local_travel", item="auto"), f"This week auto took 240 rupees, under {TRAVEL}.")])
def test_a_filtered_answer_that_says_it_is_used(store, mine, filters, reply):
    assert ask_about(store, mine, **WEEK, **filters, reply=reply) == reply


def test_category_name_is_checked_in_the_chosen_language(store, mine):
    period_text, label = strings("hi-IN")["period_this_week"], strings("hi-IN")["cat_local_travel"]
    for name, used in ((label, True), (TRAVEL, False)):
        reply = f"{period_text} {name} 240"
        text = ask_about(store, mine, **WEEK, category="local_travel", language="hi-IN", reply=reply)
        assert (text == reply) is used and label in text


def test_day_numbers_are_neither_refused_nor_taken_for_amounts(store, mine):
    dates = dict(start=date(2026, 12, 2), end=TODAY - timedelta(1), item="samosa")
    good = "From 2 to 24 December you spent 30 rupees on samosa."
    assert ask_about(store, mine, **dates) == good
    assert ask_about(store, mine, **dates, reply=good + " Nice!") == good + " Nice!"
    for wrong in ("From 2 to 24 December you spent 24 rupees on samosa.",
                  "From 2 to 24 December you spent 30 rupees on samosa, 2 times."):
        assert ask_about(store, mine, **dates, reply=wrong) == good


def test_item_names_are_data_not_allowed_numbers(store):
    mine = store.create_visitor("en-IN")[1]
    store.apply(mine, [spent("500 {total}", 70), spent("7up", 20)], "odd")
    sarvam = FakeSarvam(replies=["Today everything came to 90 rupees, 500 of it wasted."])
    text = ask_about(store, mine, TODAY, TODAY, sarvam=sarvam)
    assert text == "Today everything came to 90 rupees. The biggest were 500 {total}, 70 rupees, and 7up, 20 rupees."
    system, user = sarvam.asked[0]
    assert "7up" not in system["content"] and "7up" in user["content"]


def test_paise_and_large_amounts(store):
    mine = store.create_visitor("en-IN")[1]
    store.apply(mine, [spent("gold", 250000.5, "savings_gold")], "big")
    assert "2,50,000.50 rupees" in ask_about(store, mine, TODAY, TODAY)
    reply = "Today everything came to ₹250000.5, all on gold."
    assert ask_about(store, mine, TODAY, TODAY, reply=reply) == reply


@pytest.mark.parametrize("start,end,expected", [
    (TODAY, TODAY, "today"), (YESTERDAY, YESTERDAY, "yesterday"),
    (date(2026, 12, 21), TODAY, "this week"), (date(2026, 12, 14), date(2026, 12, 20), "last week"),
    (date(2026, 12, 1), TODAY, "this month"), (date(2026, 11, 1), date(2026, 11, 30), "last month"),
    (date(2026, 10, 1), date(2026, 10, 31), "in October"),
    (date(2025, 12, 1), date(2025, 12, 31), "in December 2025"),
    (date(2026, 12, 3), date(2026, 12, 3), "on 3 December"),
    (date(2026, 12, 1), YESTERDAY, "from 1 to 24 December"),
    (date(2026, 11, 20), date(2026, 12, 3), "from 20 November to 3 December"),
    (date(2025, 12, 20), date(2026, 1, 3), "from 20 December 2025 to 3 January 2026")])
def test_periods(start, end, expected):
    assert period(start, end, TODAY, EN) == expected


def test_a_range_that_is_both_week_and_month_names_its_dates():
    today = date(2026, 6, 3)
    assert period(date(2026, 6, 1), today, today, EN) == "from 1 to 3 June"


@pytest.mark.parametrize("language", LANGUAGES)
def test_every_language_states_period_and_total(store, mine, language):
    text = ask_about(store, mine, date(2026, 12, 2), YESTERDAY, "local_travel", language=language)
    words = strings(language)
    for part in ("240", "2", "24", words["month_12"], words["cat_local_travel"]):
        assert part in text
    assert "{" not in text and "2026" not in text


@pytest.mark.parametrize("language", LANGUAGES)
@pytest.mark.parametrize("item", [None, "auto"])
def test_the_check_accepts_the_app_s_own_sentences(store, mine, language, item):
    template = ask_about(store, mine, **WEEK, item=item, language=language, sarvam=FakeSarvam(fail=True))
    reply = template + " !"
    assert (item or strings(language)["everything"]).casefold() in template.casefold()
    assert ask_about(store, mine, **WEEK, item=item, language=language, reply=reply) == reply
