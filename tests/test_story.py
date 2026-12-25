import re
import unicodedata
from dataclasses import replace
from datetime import date
from itertools import product

import pytest

from app.i18n import LANGUAGES, placeholders, strings
from app.rules import CATEGORIES
from app.story import LONGEST, mood_of, script, shown, write_story
from app.summary import week_facts
from app.wording import units, untagged
from tests.test_summary import ENTRIES, SCRIPTS, entry

TODAY = date(2026, 12, 25)
MONDAY = date(2026, 12, 21)
TAGS = {"<happy>", "</happy>", "<sad>", "</sad>", "<fear>", "</fear>", "<confused>", "</confused>",
        "<whisper>", "</whisper>", "[LAUGH]", "[SIGH]"}
TAG = re.compile(r"<[^>]*>|\[[^\]]*\]")
KIND = ["health", "family_support", "school_tuition", "rent_society", "puja_festivals", "gifts_shaadi"]


def story(entries, language="en-IN"):
    return write_story(week_facts(entries, TODAY), language)


def every_story(entries, language):
    """The story in every wording the choice of variants could give."""
    facts = week_facts(entries, TODAY)
    lengths = [len(lines) for name, lines in script(language).items() if isinstance(lines, list)]
    return {write_story(facts, language, pick=lambda part, count: n % count) for n in range(max(lengths))}


def lines(language):
    return {(key, n): line for key, found in script(language).items() if key not in ("figure", "waiting")
            for n, line in enumerate(found)}


def numbers(text):
    return re.findall(r"\d[\d,]*(?:\.\d+)?", text)


@pytest.mark.parametrize("code", LANGUAGES)
def test_every_language_tells_it_with_the_same_parts_tags_and_gaps(code):
    english, found = lines("en-IN"), lines(code)
    assert found.keys() == english.keys()
    for key, line in found.items():
        assert TAG.findall(line) == TAG.findall(english[key]), key
        assert sorted(placeholders(line)) == sorted(placeholders(english[key])), key
    assert len(script(code)["waiting"]) == 3 and script(code)["figure"]


@pytest.mark.parametrize("code", LANGUAGES)
def test_tags_are_spelled_as_the_voice_knows_them_and_closed(code):
    for key, line in lines(code).items():
        found = TAG.findall(line)
        assert set(found) <= TAGS, key
        opened = [tag.strip("</>") for tag in found if tag.startswith("<")]
        assert opened[::2] == opened[1::2] and len(opened) <= 2, key
        assert not re.search(r"[<>\[\]]", TAG.sub("", line)), key
        assert sum(tag.startswith("[") for tag in found) <= 2, key


@pytest.mark.parametrize("code", LANGUAGES)
def test_each_line_is_in_its_own_script_without_any_figure_of_its_own(code):
    texts = [*lines(code).values(), *script(code)["waiting"], script(code)["figure"]]
    for text in texts:
        bare = re.sub(r"\{\w+\}", "", TAG.sub("", text))
        assert not any(map(str.isdigit, bare)), text
        for word in re.findall(r"[^\W\d_]+", bare):
            assert unicodedata.name(word[0]).startswith(SCRIPTS[code]), text


@pytest.mark.parametrize("code", LANGUAGES)
def test_nothing_attaches_to_a_name(code):
    for key, line in lines(code).items():
        assert all(after in ":,।.!" for after in re.findall(r"\{(?:category|item)\}(.)", line)), key


@pytest.mark.parametrize("code", LANGUAGES)
def test_each_part_has_a_choice(code):
    assert all(2 <= len(set(found)) == len(found) <= 3 for key, found in script(code).items() if key != "figure")


@pytest.mark.parametrize("code", LANGUAGES)
def test_the_figures_are_the_ones_from_the_facts(code):
    # 1240 in all, 340 more than by this day last week, chai 3 times for 120, about 40 each.
    for told in every_story(ENTRIES, code):
        assert numbers(told) == ["1240", "340", "3", "120", "40"]
    calm = [entry("petrol", 12_345, "fuel"), entry("milk", 50, "milk_dairy"), entry("old", 20_000, ago=7)]
    for told in every_story(calm, code):
        assert numbers(told) == ["12,395", "7605", "12,345"]


@pytest.mark.parametrize("entries,mood", [
    ([entry("petrol", 1240, "fuel"), entry("old", 2000, ago=7)], "less"),
    ([entry("petrol", 1240, "fuel"), entry("old", 900, ago=7)], "more"),
    ([entry("petrol", 1240, "fuel"), entry("old", 1240, ago=7)], "same"),
    ([entry("petrol", 1240, "fuel"), entry("old", 1200, ago=7)], "same"),
    ([entry("petrol", 1240, "fuel")], "first"),
    ([entry("chai", 40), entry("old", 900, ago=7)], "tiny"),
    ([entry("x", 5000, "health"), entry("old", 900, ago=7)], "more")])
def test_moods(entries, mood):
    assert mood_of(week_facts(entries, TODAY)) == mood


@pytest.mark.parametrize("mood", ["less", "more", "same", "first", "tiny"])
def test_the_mood_is_heard(mood):
    weeks = {"less": 2000, "more": 900, "same": 1240}
    entries = [entry("x", 100 if mood == "tiny" else 1240, "fuel")]
    entries += [entry("old", weeks[mood], "fuel", 7)] if mood in weeks else []
    # Laughs may be left out, so only the words are compared.
    openings = [shown(line.split("{")[0]) for line in script("en-IN")[f"compare_{mood}"]]
    assert all(any(opening in shown(told) for opening in openings) for told in every_story(entries, "en-IN"))


def test_repeats_are_teased_only_for_treats():
    rides = [entry("hospital auto", 100, "local_travel", n) for n in range(4)]
    assert all("[SIGH]" not in told and "hospital" not in told for told in every_story(rides, "en-IN"))
    treats = [entry("samosa", 100, "chai_snacks", n) for n in range(4)]
    told = every_story(treats, "en-IN")
    assert all("samosa" in one for one in told) and any("[SIGH]" in one for one in told)


def test_one_category_is_not_counted_twice():
    for told in every_story([entry("petrol", 1240, "fuel")], "en-IN"):
        assert numbers(told) == ["1240"] and "Petrol and diesel" in told


@pytest.mark.parametrize("code", LANGUAGES)
def test_the_advice_names_what_can_be_cut_and_says_to_spend_less(code):
    entries = [entry("petrol", 9000, "fuel"), entry("rice", 900, "groceries"), entry("dosa", 300, "eating_out")]
    less = {"en-IN": "less", "hi-IN": "कम", "bn-IN": "কম", "ta-IN": "குறை|கம்மி", "te-IN": "తగ్గి|తక్కువ",
            "mr-IN": "कमी", "gu-IN": "ઓછ", "kn-IN": "ಕಮ್ಮಿ", "ml-IN": "കുറ", "pa-IN": "ਘੱਟ", "od-IN": "କମ୍"}
    label = strings(code)["cat_eating_out"]
    assert all(told.count(label) == 1 for told in every_story(entries, code))
    assert all(re.search(less[code], line) for line in script(code)["advice_category"])


def test_the_same_facts_give_the_same_story_and_others_another():
    assert story(ENTRIES) == story(list(ENTRIES))
    told = {re.sub(r"\d", "", story([entry("petrol", 1000 + n, "fuel")])) for n in range(20)}
    assert len(told) > 5


FIRST_DAY = [entry("chai", 40), entry("auto", 120, "local_travel")]


@pytest.mark.parametrize("code", LANGUAGES)
@pytest.mark.parametrize("entries", [FIRST_DAY, [entry("coffee", 90), entry("cab", 250, "local_travel")]])
def test_a_first_day_ends_with_his_joke_and_without_a_saving_tip(code, entries):
    joke = script(code)["closing"][1]
    assert "[LAUGH]" in joke
    tips = [line for part in ("advice_top", "advice_category", "advice_repeat") for line in script(code)[part]]
    for told in {*every_story(entries, code), story(entries, code)}:
        assert told.endswith(joke)
        assert (script(code)["compare_tiny"][2] in told) == (entries is FIRST_DAY)
        assert any(line in told for line in script(code)["advice_tiny"])
        assert not any(line.split("{")[0] in told for line in tips)


def test_other_weeks_do_not_always_end_with_the_joke():
    old = entry("old", 900, "fuel", 7)
    endings = {story([entry("petrol", 2000 + n, "fuel"), old]).rpartition("</happy>")[2] for n in range(20)}
    assert len(endings) > 1


def test_someone_who_was_away_is_not_told_the_book_is_new():
    entries = [entry("petrol", 1240, "fuel"), entry("old", 900, ago=20)]
    for told in every_story(entries, "en-IN"):
        assert "the page was blank" in told


@pytest.mark.parametrize("code", LANGUAGES)
@pytest.mark.parametrize("last", [None, 900, 1240, 2000])
def test_he_laughs_at_most_twice(code, last):
    entries = [e for e in ENTRIES if e.day >= MONDAY] + ([entry("old", last, "fuel", 7)] if last else [])
    found = [told.count("[LAUGH]") for told in every_story(entries, code)]
    assert max(found) == 2 and not any("  " in told or "[LAUGH] [LAUGH]" in told for told in every_story(entries, code))


def test_facts_are_not_changed_by_telling():
    facts = week_facts(ENTRIES, TODAY)
    before = replace(facts)
    write_story(facts, "hi-IN")
    assert facts == before


NASTY = "<shout>[CRY]\n＜happy＞［LAUGH］\u2028chai</shout>"


def test_names_cannot_act_as_tags():
    assert untagged(NASTY) == "shout CRY happy LAUGH chai /shout"
    entries = [entry(NASTY, 100, ago=n) for n in range(4)]
    for told in every_story(entries, "en-IN"):
        assert set(TAG.findall(told)) <= TAGS and "\n" not in told and "\u2028" not in told
        assert "CRY happy LAUGH chai" in told
    for told in every_story([entry("x", 5000, "[SIGH]<sad>")], "en-IN"):
        assert "[SIGH]" not in told and "<sad>" not in told and "SIGH sad" in told


@pytest.mark.parametrize("sign", "<>[]＜＞［］﹤﹥﹇﹈‹›〈〉⟨⟩❮❯˂˃【】〔〕≮≯")
def test_nothing_that_looks_like_a_bracket_is_left(sign):
    assert untagged(f"chai{sign}SIGH") == "chai SIGH"


def test_letters_outside_the_basic_plane_count_twice():
    assert (units("a😀क"), units("\ud800")) == (4, 1)
    entries = [entry("𑀓" * 60, 100, ago=n) for n in range(4)]
    assert all(units(told) <= LONGEST for told in every_story(entries, "ta-IN"))


def test_pictures_in_a_name_are_not_read_out():
    assert untagged("chai ☕️😀 40") == "chai 40"
    for told in every_story([entry("👨\u200d👩\u200d👧", 100, ago=n) for n in range(4)], "en-IN"):
        assert "Chai and snacks" in told


@pytest.mark.parametrize("category", ["<>", "[]"])
def test_a_name_made_only_of_brackets_is_left_out(category):
    for told in every_story([entry("x", 5000, category)], "en-IN"):
        assert numbers(told) == ["5000"] and ": ." not in told
    for told in every_story([entry("<>", 100, ago=n) for n in range(4)], "en-IN"):
        assert "Chai and snacks" in told


def test_braces_in_a_name_are_only_text():
    assert "{total}" in story([entry("{total}", 100, ago=n) for n in range(4)])


@pytest.mark.parametrize("code", LANGUAGES)
def test_the_longest_story_fits_and_still_ends_properly(code):
    name, custom = "क" * 60, "ख" * 30

    def costly(item, category, ago=0):
        return replace(entry(item, 1, category, ago), amount_paise=99_999_999)

    chai = [costly(name, "chai_snacks", n) for n in range(4)]
    weeks = [[*chai, entry("old", 1, ago=7)], chai, [*chai, entry("old", 9_000_000, ago=7)],
             [costly("x", custom), entry("y", 1, "eating_out"), entry("old", 1, ago=7)],
             [costly("x", "fuel"), entry("y", 1, custom)]]
    assert LONGEST < 500
    for entries, told in ((e, t) for e in weeks for t in every_story(e, code)):
        assert units(told) <= LONGEST
        endings = [*script(code)["closing"], *script(code)["closing_gentle"]]
        assert any(told.endswith(ending) for ending in endings)
        assert "{" not in told


def test_a_part_that_does_not_fit_is_left_out_whole():
    entries = [entry("क" * 400, 100, ago=n) for n in range(4)]
    for told in every_story(entries, "en-IN"):
        assert units(told) <= LONGEST and "क" not in told and numbers(told) == ["400"]


@pytest.mark.parametrize("code", LANGUAGES)
@pytest.mark.parametrize("last", [None, 900, 1240, 2000])
def test_a_usual_story_is_short_and_loses_nothing_even_in_its_longest_wording(code, last):
    entries = [e for e in ENTRIES if e.day >= MONDAY] + ([entry("old", last, ago=7)] if last else [])

    def wordiest(part, count):
        return max(range(count), key=lambda n: len(script(code)[part][n]))

    told = write_story(week_facts(entries, TODAY), code, pick=wordiest)
    assert numbers(told)[-1] == "40" and len(shown(told)) <= 410


def test_no_figure_follows_a_no_which_would_be_read_as_number():
    assert not [line for line in lines("en-IN").values() if re.search(r"\bno\. *(?:<[^>]*>|\[\w+\])* *\{", line, re.I)]


def test_what_is_shown_has_no_tags():
    assert shown("<happy>Come! [LAUGH] Sit.</happy> [SIGH] It is 5 rupees... <sad>[SIGH] chai.</sad>") == (
        "Come! Sit. It is 5 rupees... chai.")


def test_every_known_category_can_be_told():
    for category, code in product(CATEGORIES, LANGUAGES):
        assert strings(code)[f"cat_{category}"] in story([entry("x", 5000, category)], code)
