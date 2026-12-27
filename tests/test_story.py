import re
import unicodedata
from dataclasses import replace
from datetime import date
from itertools import product

import pytest

from app.i18n import LANGUAGES, placeholders, strings
from app.story import LONGEST, mood_of, script, shown, write_story
from app.summary import EVERYDAY, week_facts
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


def every_story(entries, language, gullak=None):
    """The story in every wording the choice of variants could give."""
    facts = week_facts(entries, TODAY)
    found, waiting = set(), [()]
    while waiting:
        path = waiting.pop()
        counts = []

        def pick(part, count):
            counts.append(count)
            return path[len(counts) - 1] if len(counts) <= len(path) else 0

        found.add(write_story(facts, language, pick, gullak=gullak))
        # Every other answer to each question that this telling asked for the first time.
        for place in range(len(path), len(counts)):
            start = path + (0,) * (place - len(path))
            waiting.extend(start + (other,) for other in range(1, counts[place]))
    return found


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
    assert all(2 <= len(set(found)) == len(found) <= 4 for key, found in script(code).items() if key != "figure")


@pytest.mark.parametrize("code", LANGUAGES)
def test_the_figures_are_the_ones_from_the_facts(code):
    # 1240 in all, 340 more than by this day last week.
    assert {tuple(numbers(told)) for told in every_story(ENTRIES, code)} == {("1240", "340", "3")}
    less = [entry("petrol", 12_345, "fuel"), entry("milk", 50, "milk_dairy"), entry("old", 20_000, "fuel", 7)]
    assert {tuple(numbers(told)) for told in every_story(less, code)} == {("12,395", "7605")}
    same = [*less[:2], entry("old", 12_395, "fuel", 7)]
    assert {tuple(numbers(told)) for told in every_story(same, code)} == {("12,395",), ("12,395", "12,345")}
    # Chai 3 times for 120, about 40 each.
    chai = [*[e for e in ENTRIES if e.day >= MONDAY], entry("old", 1240, "fuel", 7)]
    assert {tuple(numbers(told)) for told in every_story(chai, code)} == {
        ("1240",), ("1240", "3", "40"), ("1240", "3", "120")}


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
    endings = [shown(line.split("}")[-1]) for line in script("en-IN")[f"compare_{mood}"]]
    heard = [any(ending in shown(told) for ending in endings) for told in every_story(entries, "en-IN")]
    assert any(heard) and (all(heard) or mood in ("same", "first"))


def test_repeats_are_teased_only_for_treats():
    rides = [entry("hospital auto", 100, "local_travel", n) for n in range(4)]
    assert all("[SIGH]" not in told and "hospital" not in told for told in every_story(rides, "en-IN"))
    treats = [entry("samosa", 100, "chai_snacks", n) for n in range(4)]
    told = every_story(treats, "en-IN")
    assert any("samosa" in one and "[SIGH]" in one for one in told) and any("samosa" not in one for one in told)


@pytest.mark.parametrize("code", LANGUAGES)
@pytest.mark.parametrize("before,part", [(900, "compare_more_repeat"), (3000, "compare_less_repeat")])
def test_the_repeated_treat_is_always_named_when_spending_rose_or_fell(code, before, part):
    entries = [*[entry("samosa", 40, ago=n) for n in range(4)], entry("petrol", 1240, "fuel"),
               entry("old", before, "fuel", 7)]
    endings = [shown(line.split("{count}")[-1]) for line in script(code)[part]]
    for told in every_story(entries, code):
        assert "samosa" in told and any(ending in shown(told) for ending in endings)


@pytest.mark.parametrize("code", LANGUAGES)
@pytest.mark.parametrize("before", [900, 3000])
def test_other_costlier_and_cheaper_weeks_may_name_the_largest_category(code, before):
    old, label = entry("old", before, "fuel", 7), strings(code)["cat_fuel"]
    told = every_story([entry("petrol", 1240, "fuel"), entry("rice", 100, "groceries"), old], code)
    assert any(label in one for one in told) and any(label not in one for one in told)
    # With only one category there is no largest one.
    assert not any(label in one for one in every_story([entry("petrol", 1240, "fuel"), old], code))


def test_one_category_is_not_counted_twice():
    told = every_story([entry("petrol", 1240, "fuel")], "en-IN")
    assert all(numbers(one) == ["1240"] for one in told) and any("Petrol and diesel" in one for one in told)


def test_the_same_facts_give_the_same_story_and_others_another():
    assert story(ENTRIES) == story(list(ENTRIES))
    told = {re.sub(r"\d", "", story([entry("petrol", 1000 + n, "fuel")])) for n in range(20)}
    assert len(told) > 10


FIRST_DAY = [entry("chai", 40), entry("auto", 120, "local_travel")]


@pytest.mark.parametrize("code", LANGUAGES)
@pytest.mark.parametrize("entries", [FIRST_DAY, [entry("coffee", 90), entry("cab", 250, "local_travel")]])
def test_a_first_day_ends_with_his_joke_and_without_a_saving_tip(code, entries):
    joke = script(code)["closing"][1]
    assert "[LAUGH]" in joke
    for told in {*every_story(entries, code), story(entries, code)}:
        assert told.endswith(joke)
        assert (shown(script(code)["compare_tiny"][2]) in shown(told)) == (entries is FIRST_DAY)


def test_other_weeks_do_not_always_end_with_the_joke():
    old = entry("old", 900, "fuel", 7)
    endings = {story([entry("petrol", 2000 + n, "fuel"), old]).rpartition("</happy>")[2] for n in range(20)}
    assert len(endings) > 1


def test_someone_who_was_away_is_not_told_the_book_is_new():
    entries = [entry("petrol", 1240, "fuel"), entry("old", 900, ago=20)]
    for told in every_story(entries, "en-IN"):
        assert "the page was blank" in told
    # Also when last week's first entry came on a later weekday than today's.
    for told in every_story([entry("petrol", 1240, "fuel"), entry("late", 900, ago=6)], "en-IN"):
        assert "the page was blank" in told


@pytest.mark.parametrize("code", LANGUAGES)
@pytest.mark.parametrize("last", [None, 900, 1240, 2000])
def test_he_laughs_at_most_once(code, last):
    entries = [e for e in ENTRIES if e.day >= MONDAY] + ([entry("old", last, "fuel", 7)] if last else [])
    found = [told.count("[LAUGH]") for told in every_story(entries, code)]
    assert max(found) == (0 if last == 900 else 1) and not any("  " in told or "[LAUGH] [LAUGH]" in told for told in every_story(entries, code))


def test_facts_are_not_changed_by_telling():
    facts = week_facts(ENTRIES, TODAY)
    before = replace(facts)
    write_story(facts, "hi-IN")
    assert facts == before


NASTY = "<cry>[CRY]\n＜sad＞［LAUGH］\u2028chai</b>"


def test_names_cannot_act_as_tags():
    assert untagged(NASTY) == "cry CRY sad LAUGH chai /b"
    told = every_story([entry(NASTY, 100, ago=n) for n in range(4)], "en-IN")
    assert any("CRY sad LAUGH chai" in one for one in told)
    for one in told:
        assert set(TAG.findall(one)) <= TAGS and "\n" not in one and "\u2028" not in one


@pytest.mark.parametrize("sign", "<>[]＜＞［］﹤﹥﹇﹈‹›〈〉⟨⟩❮❯˂˃【】〔〕≮≯")
def test_nothing_that_looks_like_a_bracket_is_left(sign):
    assert untagged(f"chai{sign}SIGH") == "chai SIGH"


def test_letters_outside_the_basic_plane_count_twice():
    assert (units("a😀क"), units("\ud800")) == (4, 1)
    entries = [entry("𑀓" * 15, 100, ago=n) for n in range(4)]
    assert all(units(told) <= LONGEST for told in every_story(entries, "ta-IN"))


def test_pictures_in_a_name_are_not_read_out():
    assert untagged("chai ☕️😀 40") == "chai 40"
    told = every_story([entry("👨\u200d👩\u200d👧", 100, ago=n) for n in range(4)], "en-IN")
    assert any("Tea and snacks" in one for one in told) and not any("👨" in one for one in told)


@pytest.mark.parametrize("category", ["<>", "[]"])
def test_a_name_made_only_of_brackets_is_left_out(category):
    for told in every_story([entry("x", 5000, category)], "en-IN"):
        assert numbers(told) == ["5000"] and ": ." not in told
    told = every_story([entry("<>", 100, ago=n) for n in range(4)], "en-IN")
    assert any("Tea and snacks" in one for one in told)


def test_braces_in_a_name_are_only_text():
    told = every_story([entry("{total}", 100, ago=n) for n in range(4)], "en-IN")
    assert any("{total}" in one for one in told)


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


def test_a_very_long_name_is_not_teased_about():
    told = every_story([entry("क" * 31, 100, ago=n) for n in range(4)], "en-IN")
    assert not any("क" in one for one in told) and any("Tea and snacks" in one for one in told)
    assert any("क" in one for one in every_story([entry("क" * 30, 100, ago=n) for n in range(4)], "en-IN"))


def test_no_figure_follows_a_no_which_would_be_read_as_number():
    assert not [line for line in lines("en-IN").values() if re.search(r"\bno\. *(?:<[^>]*>|\[\w+\])* *\{", line, re.I)]


def test_what_is_shown_has_no_tags():
    assert shown("<happy>Come! [LAUGH] Sit.</happy> [SIGH] It is 5 rupees... <sad>[SIGH] chai.</sad>") == (
        "Come! Sit. It is 5 rupees... chai.")


def test_every_known_category_can_be_told():
    for category, code in product(EVERYDAY, LANGUAGES):
        told = every_story([entry("x", 5000, category)], code)
        assert any(strings(code)[f"cat_{category}"] in one for one in told)


def test_the_english_says_everything_in_english():
    """Only the app's own name stays as it is."""
    hindi = r"\b(?:munim|namaste|shabash|wah|chai|bahi|khata|hisaab)\b"
    texts = [*lines("en-IN").values(), *(text for key, text in strings("en-IN").items() if key != "app_title")]
    assert not [text for text in texts if re.search(hindi, str(text).replace("Bahi Khata", ""), re.I)]
