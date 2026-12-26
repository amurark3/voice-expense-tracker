"""Weeks of illness, loss, school fees or rent: he is only kind."""
import re

import pytest

from app.i18n import LANGUAGES
from app.rules import CATEGORIES, OTHER
from app.story import TREATS, script
from tests.test_story import every_story, numbers
from tests.test_summary import entry

WEEKS = {"hospital bill": ("bill", "health"), "medicine": ("medicine", "health"),
         "last rites": ("rites", "Papa ka antim sanskar"), "school fees": ("fees", "school_tuition"),
         "rent": ("rent", "rent_society")}
GENTLE = ("greeting_gentle", "closing_gentle", "total",
          "compare_first_gentle", "compare_tiny_gentle", "compare_less_gentle", "compare_same_gentle",
          "compare_more_gentle")


def week(kind, mood):
    item, category = WEEKS[kind]
    amount = 150 if mood == "tiny" else 5000
    before = {"less": 9000, "same": 5000, "more": 900}.get(mood)
    return [entry(item, amount, category)] + ([entry("old", before, category, 7)] if before else [])


def pieces(line):
    """The words of a line between its gaps."""
    return [part.strip() for part in re.split(r"\{\w+\}", line) if len(part.strip()) > 3]


def teasing(language):
    """The words that only the teasing lines say."""
    kind = " ".join(line for part in ("compare_more", "compare_more_repeat") for line in script(language)[part])
    found = [piece.strip(" .!।:,") for part in ("notice_repeat", "compare_less_repeat") for line in script(language)[part]
             for piece in re.split(r"\{\w+\}|</?\w+>|\[\w+\]", line)]
    return [piece for piece in found if len(piece) > 5 and piece not in kind]


def playful(language):
    gentle = " ".join(line for part in GENTLE for line in script(language)[part])
    return [piece for part, lines in script(language).items() if part not in (*GENTLE, "figure", "waiting")
            for line in lines for piece in pieces(line) if piece not in gentle]


@pytest.mark.parametrize("language", LANGUAGES)
@pytest.mark.parametrize("mood", ["first", "tiny", "less", "same", "more"])
@pytest.mark.parametrize("kind", WEEKS)
def test_such_a_week_has_no_laugh_joke_or_tip(kind, mood, language):
    for told in every_story(week(kind, mood), language):
        assert not set("<>[]!") & set(told), told
        assert not [piece for piece in playful(language) if piece in told], told


@pytest.mark.parametrize("language", LANGUAGES)
def test_the_gentle_lines_have_no_tags(language):
    for part in GENTLE:
        assert not [line for line in script(language)[part] if set("<>[]!") & set(line)], part


@pytest.mark.parametrize("language", LANGUAGES)
def test_much_chai_beside_a_hospital_bill_is_not_teased(language):
    entries = [entry("samosa", 40, ago=n) for n in range(4)] + [entry("bill", 4000, "health")]
    for told in every_story(entries, language):
        assert "samosa" not in told and not set("<>[]!") & set(told)


@pytest.mark.parametrize("language", LANGUAGES)
def test_being_glad_of_less_is_plain_when_last_week_was_hard(language):
    groceries = [entry("rice", 400, "groceries", n) for n in range(3)]
    gentle = [line.split("{amount}")[1] for line in script(language)["compare_less_gentle"]]
    glad = [line for line in script(language)["compare_less"]]
    for told in every_story([*groceries, entry("bill", 30_000, "health", 7)], language):
        assert any(piece in told for piece in gentle) and "[LAUGH]" not in told
        assert not any(line.replace("{amount}", "28,800") in told for line in glad)
        assert numbers(told)[1] == "28,800"
    for told in every_story([*groceries, entry("old", 3000, "fuel", 7)], language):
        assert any(line.replace("{amount}", "1800").removesuffix("</happy>").split(" [LAUGH] ")[-1] in told
                   for line in glad)


@pytest.mark.parametrize("language", LANGUAGES)
@pytest.mark.parametrize("amount,before", [(400, 900), (40, 50), (400, 1100)])
def test_nobody_laughs_or_teases_when_more_was_spent(language, amount, before):
    entries = [entry("samosa", amount, ago=n) for n in range(4)] + [entry("old", before, "fuel", 7)]
    for told in every_story(entries, language):
        assert "[LAUGH]" not in told
        assert not [piece for piece in teasing(language) if piece in told], told
        assert not any(tag in told for tag in ("<confused>", "<fear>", "<sad>"))
        assert not any(line in told for line in script(language)["compare_tiny"])


@pytest.mark.parametrize("language", LANGUAGES)
def test_the_lines_for_a_costlier_week_are_not_jokes(language):
    parts = ("compare_more", "compare_more_repeat", "compare_more_top")
    assert not [line for part in parts for line in script(language)[part] if re.search(r"\[LAUGH\]|<|!", line)]


@pytest.mark.parametrize("language", LANGUAGES)
def test_nobody_is_told_to_save_after_a_hard_or_costlier_week(language):
    proverb = script(language)["closing"][3]
    rice = [entry("rice", 450, "groceries", n) for n in range(2)]
    hospital, costlier = entry("bill", 40_000, "health", 7), entry("old", 500, "fuel", 7)
    assert not any(proverb in told for old in (hospital, costlier) for told in every_story([*rice, old], language))
    assert any(proverb in told for told in every_story([*rice, entry("old", 1500, "fuel", 7)], language))


@pytest.mark.parametrize("language", LANGUAGES)
@pytest.mark.parametrize("before", [None, 160, 900])
def test_a_joke_about_a_treat_is_not_turned_into_a_lesson(language, before):
    proverb = script(language)["closing"][3]
    samosas = [entry("samosa", 100, ago=n) for n in range(4)]
    old = [entry("old", before, "fuel", 7)] if before else []
    assert not [told for told in every_story([*samosas, *old], language) if "samosa" in told and proverb in told]


def test_alcohol_and_tobacco_are_never_filed_as_treats():
    """Such a category is told kindly and without a joke."""
    assert {"alcohol", "cigarettes", "tobacco"} <= set(re.findall(r"\w+", CATEGORIES[OTHER]))
    assert OTHER not in TREATS
