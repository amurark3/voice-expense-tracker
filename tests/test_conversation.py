from datetime import timedelta

import pytest

from tests.fakes import CHAI, FakeSarvam, done, wish
from tests.test_goal_talk import DAY, NOW, mine, say  # noqa: F401
from tests.test_pot_talk import confirmed, proposal, seed


@pytest.mark.parametrize("reply", [wish("set", saving=60000), proposal("create", name="phone", target=60000),
                                   done(dict(CHAI, item="phone", amount=60000))])
def test_undated_purpose_beats_monthly_limit_and_expense(reply, store, mine, say):
    result = say(confirmed(reply), "60,000 for a new phone")
    pot, = store.pots(mine, DAY)
    assert (pot.target, pot.name, pot.due) == (6000000, "new phone", None)
    assert not store.goal(mine) and not store.entries(mine, DAY)
    store.undo(mine, result.batch_id)
    assert not store.pots(mine, DAY)


@pytest.mark.parametrize("text", ["I paid 60000 for a new phone", "60000 for a new phone?",
                                  "60000 for a new phone or bike", "60000 for a new phone, tea 40"])
def test_no_goal_from_fragments(text, store, mine, say):
    assert not say(confirmed(proposal("create", name="new phone", target=60000)), text).batch_id
    assert not store.pots(mine, DAY)
