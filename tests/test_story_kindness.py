"""Weeks of illness, loss, school fees or rent: he is only kind."""
import re

import pytest

from app.i18n import LANGUAGES
from app.story import script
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
        assert "[LAUGH]" not in told and "samosa" not in told
        assert not any(tag in told for tag in ("<confused>", "<fear>", "<sad>"))
        assert not any(line in told for line in script(language)["compare_tiny"])


@pytest.mark.parametrize("language", LANGUAGES)
def test_the_lines_for_a_costlier_week_are_not_jokes(language):
    assert not [line for line in script(language)["compare_more"] if re.search(r"\[LAUGH\]|<|!", line)]
