from datetime import date, timedelta

import pytest

from app.i18n import LANGUAGES, strings
from app.pot_page import comparison
from app.pot_sums import Pot


@pytest.mark.parametrize("language", LANGUAGES)
def test_fixed_goal_with_room_after_purchase(language):
    today = date(2026, 12, 15)
    pot = Pot(1, "Goa trip", "trip", 1000000, today + timedelta(days=30), None,
              today - timedelta(days=10), 0, 1, 500000, 500000, today, True)
    words = strings(language)
    effect, reply = comparison(pot, 362000, None, today, words, "headphones")
    assert not effect["short"]
    assert "3,620" in reply and reply[0] == reply[0].upper()
    assert words["income_on_time"] in reply
    effect, reply = comparison(pot, 1111111, None, today, words, "headphones")
    assert effect["short"] and "11,111.11" in reply
    assert words["income_on_time"] not in reply
