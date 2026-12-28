"""A clip should last about 15 to 25 seconds, judged by how fast each voice spoke in the first live run."""
import re
from dataclasses import replace

import pytest

from app.i18n import LANGUAGES, strings
from app.story import LONGEST_TEASED, shown
from app.summary import EVERYDAY
from tests.test_story import every_story
from tests.test_summary import entry

MOST_SECONDS = 25
MOST_FOR_EXTREMES = 28  # with a very long name, paise and sums near a lakh
# Letters a second, with DIGIT letters for each figure read out and SOUND for each laugh or sigh.
SPEED = {"hi-IN": 12.8, "bn-IN": 9.3, "ta-IN": 12.8, "te-IN": 10.1, "mr-IN": 12.1, "gu-IN": 9.8,
         "kn-IN": 11.2, "ml-IN": 9.7, "pa-IN": 11.8, "od-IN": 11.3, "en-IN": 10.8,
         "hi-Latn-IN": 13.4}  # the speed of Hindi, for the letters Hinglish needs more
DIGIT, SOUND = 5, 10
NAMES = {"hi-IN": "समोसा और कटिंग चाय", "bn-IN": "সিঙাড়া আর দুধ চা", "ta-IN": "மசால் தோசை, காபி",
         "te-IN": "మిర్చి బజ్జీ, టీ", "mr-IN": "वडापाव आणि चहा", "gu-IN": "ખમણ અને કટિંગ ચા",
         "kn-IN": "ಮಸಾಲೆ ದೋಸೆ, ಕಾಫಿ", "ml-IN": "പഴംപൊരി, ചായ", "pa-IN": "ਸਮੋਸਾ ਤੇ ਚਾਹ",
         "od-IN": "ସିଙ୍ଗଡ଼ା ଆଉ ଚା", "en-IN": "samosa and cutting chai",
         "hi-Latn-IN": "Samosa aur cutting chai"}

TREATS = {"hi-IN": "समोसा", "bn-IN": "সিঙাড়া", "ta-IN": "பஜ்ஜி", "te-IN": "మిర్చి బజ్జీ", "mr-IN": "वडापाव",
          "gu-IN": "ખમણ", "kn-IN": "ಮಸಾಲೆ ದೋಸೆ", "ml-IN": "പഴംപൊരി", "pa-IN": "ਸਮੋਸਾ", "od-IN": "ସିଙ୍ଗଡ଼ା", "en-IN": "samosa",
          "hi-Latn-IN": "Samosa"}


def seconds(told, language):
    text = shown(told)
    digits = sum(map(str.isdigit, text))
    sounds = len(re.findall(r"\[[A-Z]+\]", told))
    return (len(text) + (DIGIT - 1) * digits + SOUND * sounds) / SPEED[language]


def usual_weeks(language):
    """Every direction a week of 1,380 rupees can take, with and without a repeated treat."""
    treats = [entry(TREATS[language], 45, ago=n) for n in range(4)] + [entry("x", 1200, "fuel")]
    plain = [entry("x", 1200, "fuel"), entry("y", 180, "groceries")]
    for now in (treats, plain):
        yield now
        for before in (900, 1380, 2075):
            yield [*now, entry("old", before, "fuel", 7)]


def with_paise(entries):
    return [replace(e, amount_paise=e.amount_paise + 25) for e in entries]


def weeks(language):
    """Every kind of week, with long amounts and names."""
    name = f"{NAMES[language]} {NAMES[language]}"[:LONGEST_TEASED].strip()
    wordiest = max(EVERYDAY, key=lambda key: len(strings(language)[f"cat_{key}"]))
    treats = [entry(name, 1125, ago=n) for n in range(4)] + [entry("x", 94_265, "fuel")]
    plain = [entry("x", 87_654, wordiest), entry("y", 11_111, "fuel")]
    only = [entry("x", 98_765, wordiest)]
    hard = [entry("x", 1_23_456, "health")]
    tiny = [entry(NAMES[language], 45, ago=n) for n in range(4)]
    for now in (treats, with_paise(treats), plain, with_paise(plain), only, hard, tiny):
        total = sum(e.amount_paise for e in now) // 100
        yield now
        yield [*now, entry("before", 900, "fuel", 20)]
        for before in (max(1, total // 5), total, total + 87_654):
            yield [*now, entry("old", before, "fuel", 7)]
            yield [*now, entry("old", before, "health", 7)]


@pytest.mark.parametrize("language", LANGUAGES)
def test_every_story_of_a_usual_week_is_short_enough(language):
    longest = max((one for week in usual_weeks(language) for one in every_story(week, language)),
                  key=lambda one: seconds(one, language))
    assert seconds(longest, language) <= MOST_SECONDS, longest


@pytest.mark.parametrize("language", LANGUAGES)
def test_even_the_longest_possible_story_is_not_much_longer(language):
    longest = max((one for week in weeks(language) for one in every_story(week, language)),
                  key=lambda one: seconds(one, language))
    assert seconds(longest, language) <= MOST_FOR_EXTREMES, longest


@pytest.mark.parametrize("language", LANGUAGES)
def test_even_the_shortest_story_is_a_story(language):
    assert min(seconds(one, language) for week in weeks(language) for one in every_story(week, language)) > 6
