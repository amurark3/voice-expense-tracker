import pytest

from tests.conversation_cases import TALKS, contract, correct


@pytest.mark.parametrize("lang", TALKS)
@pytest.mark.parametrize("monthly", [False, True])
def test_owners_conversation(store, lang, monthly):
    for i, text, result, turn, pots in contract(store, lang, monthly):
        assert bool(result.batch_id) == (i in (0, 5, 6, 8)), text
        assert correct(i, result, turn, pots), (text, result)
