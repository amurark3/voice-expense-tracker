"""What an independent review of the conversation found. Each of these saved, lost or answered the wrong thing."""
from datetime import timedelta

import pytest

from app.rules import Action
from tests.fakes import CHAI, FakeSarvam, ask, done, looking, same, wish
from tests.test_conversation_doubt import IT, habit
from tests.test_goal_talk import DAY, NOW, SHOES, mine, say  # noqa: F401
from tests.test_pot_talk import confirmed, proposal, seed

BUS = dict(CHAI, item="bus", amount=50, category="local_travel")
YESTERDAY = DAY - timedelta(1)


def prices(store, mine):
    return {(e.item, e.day): e.amount_paise // 100 for e in store.entries(mine, DAY - timedelta(5))}


def total(store, mine, day=DAY, **what):
    return FakeSarvam(replies=[done(lookup=looking(str(day), str(day), **what))])


@pytest.mark.parametrize("phrase", [*IT, "en:make the chai 30", "hi:chai 30 कर दो"])
def test_a_count_is_not_taken_for_a_price(phrase, store, mine, say):
    lang, text = phrase.split(":")
    say(FakeSarvam(replies=[done(CHAI)]), "chai 40")
    asked = say(FakeSarvam(), text.replace("30", "2"), "b", language=lang+"-IN")
    assert not asked.batch_id and "40" in asked.question and prices(store, mine) == {("chai", DAY): 40}
    assert say(FakeSarvam(), "yes", "c").batch_id and prices(store, mine) == {("chai", DAY): 2}


def test_a_small_price_may_still_be_corrected(store, mine, say):
    say(FakeSarvam(replies=[done(dict(CHAI, item="toffee", amount=5))]), "toffee 5")
    assert say(FakeSarvam(), "make it 4", "b").batch_id


def test_a_goal_in_focus_and_an_expense_with_part_of_its_name(store, mine, say):
    say(FakeSarvam(replies=[done(dict(CHAI, item="phone", amount=299))]), "phone 299")
    say(FakeSarvam(), "60,000 for a new phone", "b")
    asked = say(FakeSarvam(), "make the phone 50,000", "c")
    assert not asked.batch_id and "new phone" in asked.question and "299" in asked.question


def test_the_same_name_on_the_day_that_was_just_shown(store, mine, say):
    store.apply(mine, [Action("add", None, "Swiggy", rupees*100, "eating_out", day)
                       for rupees, day in ((310, YESTERDAY), (350, DAY))], "seed")
    say(total(store, mine, YESTERDAY, category="eating_out"), "food yesterday?")
    asked = say(FakeSarvam(), "make the swiggy 300", "b")
    assert not asked.batch_id and "310" in asked.question and "350" in asked.question


@pytest.mark.parametrize("phrase", ["en:add 10 to it", "hi:इसमें 10 डाल दो", "mr:त्यात 10 टाक", "od:ସେଥିରେ 10 ରଖ"])
def test_adding_to_it_right_after_an_expense_is_no_deposit(phrase, store, mine, say):
    lang, text = phrase.split(":")
    say(FakeSarvam(), "60,000 for a new phone")
    say(FakeSarvam(replies=[done(CHAI)]), "chai 40", "b")
    asked = say(FakeSarvam(), text, "c", language=lang+"-IN")
    assert not asked.batch_id and "new phone" in asked.question and not store.pots(mine, DAY)[0].saved
    assert say(FakeSarvam(), "yes", "d").batch_id and store.pots(mine, DAY)[0].saved == 1000


@pytest.mark.parametrize("text", ["bus", "Bus.", "the bus", "50", "बस", "chai"])
def test_a_name_or_a_price_answers_which_one(text, store, mine, say):
    name = "बस" if text == "बस" else "bus"
    say(FakeSarvam(replies=[done(CHAI, dict(BUS, item=name))]), f"chai 40 {name} 50")
    assert say(FakeSarvam(), "make it 30", "b").question
    assert say(FakeSarvam(), text, "c").batch_id
    assert prices(store, mine)["chai" if text == "chai" else name, DAY] == 30


def test_an_old_name_does_not_answer_which_one(store, mine, say):
    say(FakeSarvam(replies=[done(CHAI, BUS)]), "chai 40 bus 50")
    say(FakeSarvam(), "make it 30", "b")
    bus = next(e for e in store.entries(mine, DAY) if e.item == "bus")
    store.apply(mine, [Action("change", bus.id, None, 6000, None, None)], "elsewhere")
    assert not say(FakeSarvam(), "bus", "c").batch_id


LAST = """en:delete the last one|hi:आखिरी वाला हटा दो|bn:শেষেরটা মুছে দাও|ta:கடைசியை நீக்கு|te:చివరిది తీసేయి|mr:शेवटचा काढून टाक
gu:છેલ્લી એન્ટ્રી કાઢી નાખો|kn:ಕೊನೆಯದನ್ನು ತೆಗೆದುಹಾಕಿ|ml:അവസാനത്തെ കളയൂ|pa:ਆਖਰੀ ਵਾਲਾ ਹਟਾ ਦਿਓ|od:ଶେଷଟା ହଟାଇ ଦିଅ""".replace("\n", "|").split("|")


@pytest.mark.parametrize("later", [1, 3600])
@pytest.mark.parametrize("phrase", LAST)
def test_the_last_one_says_which(phrase, later, store, mine, say):
    lang, text = phrase.split(":")
    chai = say(FakeSarvam(replies=[done(BUS, CHAI)]), "bus 50 chai 40").changes[-1].after
    result = say(FakeSarvam(replies=[done(dict(type="delete", entry_id=chai.id))]), text, "b",
                 NOW+timedelta(seconds=later), lang+"-IN")
    assert result.batch_id and prices(store, mine) == {("bus", DAY): 50}


def test_the_last_one_is_asked_about_when_another_was_just_shown(store, mine, say):
    store.apply(mine, [Action("add", None, "auto", 9000, "local_travel", YESTERDAY)], "seed")
    chai = say(FakeSarvam(replies=[done(CHAI)]), "chai 40").changes[0].after
    say(total(store, mine, YESTERDAY, category="local_travel"), "auto yesterday?", "b")
    assert not say(FakeSarvam(replies=[done(dict(type="delete", entry_id=chai.id))]), "delete the last one", "c").batch_id


@pytest.mark.parametrize("text,action", [("chai was 45, not 40", dict(type="change", amount=45)),
                                         ("remove the chai", dict(type="delete"))])
def test_a_name_that_was_said_needs_no_focus(text, action, store, mine, say):
    store.apply(mine, [Action("add", None, "chai", 4000, "chai_snacks", DAY)], "by hand")
    number = store.entries(mine, DAY)[0].id
    fake = FakeSarvam(replies=[done(dict(action, entry_id=number)), same(1)])
    assert say(fake, text).batch_id
