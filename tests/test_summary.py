import re
import unicodedata
from datetime import date, timedelta

import pytest

from app.i18n import LANGUAGES, placeholders, strings
from app.rules import CATEGORIES
from app.store import Entry
from app.summary import week_facts, write_summary

TODAY = date(2026, 12, 25)


def entry(item, rupees, category="chai_snacks", ago=0):
    return Entry(1, 1, item, rupees * 100, category, TODAY - timedelta(ago), False, 1)


ENTRIES = [entry("Chai", 40), entry("chai", 40, ago=1), entry("chai", 40, ago=2),
           entry("petrol", 1120, "fuel"), entry("old", 900, ago=7), entry("later last week", 5000, ago=5)]


def test_facts():
    facts = week_facts(ENTRIES, TODAY)
    assert (facts.total, facts.last_week) == ("1240", "900")
    assert (facts.top_category, facts.top_amount) == ("fuel", "1120")
    assert (facts.repeat_item, facts.repeat_count, facts.repeat_total) == ("chai", 3, "120")


def test_empty_week_has_no_facts():
    assert week_facts([entry("old", 900, ago=7)], TODAY) is None


def test_summary_states_every_figure():
    facts = week_facts(ENTRIES, TODAY)
    assert write_summary(facts, "en-IN") == (
        "This week you spent 1240 rupees. 340 rupees more than this time last week. "
        "The most went on Petrol and diesel, 1120 rupees. "
        "Chai came up 3 times, 120 rupees in all. One less next week saves about 40 rupees.")


@pytest.mark.parametrize("last,words", [(1300, "60 rupees less"), (1240, "same as"), (1200, "40 rupees more")])
def test_change_from_last_week(last, words):
    facts = week_facts([entry("petrol", 1240, "fuel"), entry("x", last, ago=7)], TODAY)
    assert words in write_summary(facts, "en-IN")


def test_nothing_last_week_is_not_compared():
    facts = week_facts([entry("petrol", 1240, "fuel")], TODAY)
    assert facts.last_week is None
    assert write_summary(facts, "en-IN") == (
        "This week you spent 1240 rupees. It all went on Petrol and diesel.")


def test_suggestion_never_targets_needs():
    facts = week_facts([entry("medicine", 50, "health", n) for n in range(4)], TODAY)
    assert (facts.repeat_item, facts.tip_category) == (None, None)


def test_suggestion_without_repeats_names_a_category():
    facts = week_facts([entry("rent", 9000, "rent_society"), entry("dosa", 300, "eating_out")], TODAY)
    text = write_summary(facts, "en-IN")
    assert text.endswith("To save a little, spend less on Eating out. It came to 300 rupees.")


@pytest.mark.parametrize("language", LANGUAGES)
@pytest.mark.parametrize("others", [[], [entry("milk", 50, "milk_dairy")]])
def test_the_same_category_amount_is_not_said_twice(language, others):
    text = write_summary(week_facts([entry("dosa", 300, "eating_out"), *others], TODAY), language)
    assert text.count("300") == 1 and text.count(strings(language)["cat_eating_out"]) == 1
    assert text.endswith(strings(language)["tip_top"])


@pytest.mark.parametrize("language", LANGUAGES)
def test_longest_summary_fits(language):
    name, category = "क" * 60, "ख" * 30
    entries = [entry(name, 99_999, "eating_out", n) for n in range(4)]
    entries += [entry("x", 999_999, category), entry("old", 1, ago=7)]
    text = write_summary(week_facts(entries, TODAY), language)
    assert len(text) <= 350 and "13,99,995" in text


def test_every_language_is_complete():
    english = strings("en-IN")
    assert len(LANGUAGES) == 12
    for code in LANGUAGES:
        found = strings(code)
        assert found.keys() == english.keys(), code
        assert all(found.values()), code
        for key, value in english.items():
            holes = {p for p in ("{total}", "{category}", "{amount}", "{item}", "{count}") if p in value}
            assert all(h in found[key] for h in holes), (code, key)
    assert {f"cat_{c}" for c in CATEGORIES} <= english.keys()


SCREEN = """mic_ready mic_listening mic_working mic_done mic_answer mic_failed undo undone cancel
play hear_week edit_title field_item field_amount field_category field_date save delete new_category
change_language typed_open typed_example mic_help_title mic_help_body first_example empty_list today yesterday
this_week gave_up err_no_visitor err_not_found err_undo_conflict err_too_large err_bad_audio err_not_heard
err_not_understood err_invalid err_no_name err_limit err_unavailable err_forbidden err_offline sign_in_google sign_out
keep_list""".split()
BUTTONS = """mic_ready mic_working mic_done mic_answer undo undone cancel play hear_week save delete new_category
change_language typed_open typed_send close sign_in_google sign_out retry""".split()
SCRIPTS = {"hi-IN": "DEVANAGARI", "mr-IN": "DEVANAGARI", "bn-IN": "BENGALI", "ta-IN": "TAMIL", "te-IN": "TELUGU",
           "gu-IN": "GUJARATI", "kn-IN": "KANNADA", "ml-IN": "MALAYALAM", "pa-IN": "GURMUKHI", "od-IN": "ORIYA",
           "en-IN": "LATIN", "hi-Latn-IN": "LATIN"}
FAMILIAR = {"Bahi", "Khata", "Google", "UPI", "EMI", "OTT", "Wi", "Fi", "aA", "Pay", "PhonePe", "Paytm", "Chrome", "AI", "Sarvam"}


def test_screen_has_every_message():
    assert set(SCREEN) | set(BUTTONS) <= strings("en-IN").keys()


@pytest.mark.parametrize("code", LANGUAGES)
def test_placeholders_match_english(code):
    english, found = strings("en-IN"), strings(code)
    for key in english:
        assert sorted(placeholders(found[key])) == sorted(placeholders(english[key])), key


@pytest.mark.parametrize("code", ["hi-IN", "pa-IN", "gu-IN", "kn-IN", "ml-IN"])
def test_nothing_attaches_to_a_name_whose_ending_would_change(code):
    for key, text in strings(code).items():
        for after in re.findall(r"\{(?:what|category|item2?)\}(.)", text):
            assert after in ":,।.?" or key == "spent_all", (key, text)


@pytest.mark.parametrize("code", LANGUAGES)
def test_right_script_and_short_buttons(code):
    for key, text in strings(code).items():
        bare = re.sub(r"\{\w+\}", "", text)
        for word in re.findall(r"[^\W\d_]+", bare):
            if word not in FAMILIAR:
                assert unicodedata.name(word[0]).startswith(SCRIPTS[code]), (key, text)
    for key in BUTTONS:
        width = sum(not unicodedata.category(c).startswith("M") for c in strings(code)[key])
        assert width <= 24, (key, strings(code)[key])


@pytest.mark.parametrize("code", LANGUAGES)
def test_labels_do_not_repeat(code):
    words = strings(code)
    for prefix in ("cat_", "month_"):
        labels = [v for k, v in words.items() if k.startswith(prefix)]
        assert len(set(labels)) == len(labels)


def test_unknown_language_is_refused():
    with pytest.raises(KeyError):
        strings("../../config")


def test_callers_cannot_change_shared_strings():
    strings("en-IN")["undo"] = "x"
    assert strings("en-IN")["undo"] != "x"


@pytest.mark.parametrize("ago,returning", [(4, False), (5, True), (6, True), (7, True), (30, True)])
def test_anything_from_before_this_week_makes_a_known_visitor(ago, returning):
    """Today is a Friday, so four days ago was Monday."""
    assert week_facts([entry("chai", 40), entry("old", 900, ago=ago)], TODAY).returning is returning
