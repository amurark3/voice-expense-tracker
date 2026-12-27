import pytest

from tests.test_goal_talk import DAY, mine, say  # noqa: F401
from tests.test_pot_talk import confirmed, proposal, seed


@pytest.mark.parametrize("text", [
    "For Phone the date can't move", "Phone date is fixed", "Phone की तारीख नहीं बदल सकती",
    "Phone এর তারিখ বদলানো যাবে না", "Phone தேதி மாறக்கூடாது", "Phone తేదీ మారకూడదు",
    "Phone ची तारीख बदलता येणार नाही", "Phone ની તારીખ બદલી શકાય નહીં",
    "Phone ದಿನಾಂಕ ಬದಲಾಗಬಾರದು", "Phone തീയതി മാറ്റാൻ പറ്റില്ല", "Phone ਦੀ ਤਾਰੀਖ ਨਹੀਂ ਬਦਲ ਸਕਦੀ",
    "Phone ତାରିଖ ବଦଳିବ ନାହିଁ"])
def test_only_the_date_is_fixed(text, store, mine, say):
    seed(store, mine, "Phone")
    result = say(confirmed(proposal("edit", name="Phone", fixed=True)), text)
    assert result.batch_id and store.pots(mine, DAY)[0].fixed
    assert say(confirmed(proposal("edit", name="Phone", fixed=False)), "Phone date can move", "b").batch_id
    assert not store.pots(mine, DAY)[0].fixed


def test_one_goal_can_be_fixed_without_repeating_its_name(store, mine, say):
    seed(store, mine, "Phone")
    assert say(confirmed(proposal("edit", fixed=True)), "the date can’t move").batch_id
    assert store.pots(mine, DAY)[0].fixed


def test_fixed_creation_and_withdrawal_answer(store, mine, say):
    fake = confirmed(proposal("create", name="Phone", target=3000, fixed=True, by="2027-03-31"))
    assert say(fake, "Save 3000 for Phone by March, the date can't move").batch_id
    assert store.pots(mine, DAY)[0].fixed
    assert say(confirmed(proposal("put", name="Phone", amount=100)), "put 100 in Phone", "b").batch_id
    result = say(confirmed(proposal("take", name="Phone", amount=50)), "take 50 from Phone", "c")
    assert "2950" in result.answer and "31 March" in result.answer


@pytest.mark.parametrize("text,fixed", [
    ("Phone date can't move", False), ("Phone date can move", True),
    ("Change Phone goal", True), ("Phone date is fixed?", True),
    ("Don't make Phone date fixed", True), ("Phone date is fixed", 1),
    ("Phone date is fixed", "true"), ("Phone date is fixed or flexible", True),
    ("Phone date is fixed and remove it", True)])
def test_no_guessed_or_conflicting_kind(text, fixed, store, mine, say):
    seed(store, mine, "Phone")
    result = say(confirmed(proposal("edit", name="Phone", fixed=fixed)), text)
    assert result.question and not result.batch_id and not store.pots(mine, DAY)[0].fixed


@pytest.mark.parametrize("text,fields", [
    ("Phone date can move, the date can't move", {"fixed": True}),
    ("Phone and Trip date can't move", {"fixed": True}),
    ("Phone date can't move", {"fixed": True, "target": 9000}),
    ("Phone date can't move", {"fixed": True, "rename": "date"}),
    ("Phone date can't move", {"target": 4000}),
    ("Is the Phone date fixed", {"fixed": True}),
    ("Can the Phone date move?", {"fixed": False})])
def test_date_declaration_cannot_authorize_something_else(store, mine, say, text, fields):
    seed(store, mine, "Phone")
    seed(store, mine, "Trip")
    before = store.pots(mine, DAY)
    result = say(confirmed(proposal("edit", name="Phone", **fields)), text)
    assert result.question and not result.batch_id and store.pots(mine, DAY) == before


def test_nameless_date_needs_a_choice_with_two_goals(store, mine, say):
    seed(store, mine, "Phone")
    seed(store, mine, "Bike")
    result = say(confirmed(proposal("edit", fixed=True)), "the date can't move")
    assert result.question and not result.batch_id
    assert say(confirmed(), "Bike", "answer").batch_id
    assert [p.fixed for p in store.pots(mine, DAY)] == [False, True]
