"""Where the savings goal meets the checks of entries and of prices said in words."""
import pytest

from app.goal_signs import may_wish
from app.interpret import interpret
from app.recording import handle, open_question
from app.sarvam import SarvamUnavailable
from tests.fakes import FakeSarvam, ask, done, not_found, off_topic, same, wish
from tests.test_goal_talk import DAY, NOW, SET, mine, say, spend  # noqa: F401
from tests.test_names import TODAY, WHICH, add, cost, delete, entry

DOWN = SarvamUnavailable("down")
TEA, BOX = entry("tea", 9, 40), entry("gullak", 5, 150)
HEARD = dict(planned=1, paid=0, said=0.9, amount=0.9, correction=0)


def checks(**more):
    return same(1.0, **{**HEARD, **more})


def understood(text, *replies, entries=(TEA,), talk=(), language="hi-IN", **more):
    sarvam = FakeSarvam(replies=list(replies))
    result = interpret(sarvam, text, language, list(entries), [], {}, list(talk), TODAY, **more)
    assert [reply for reply in sarvam.replies if not isinstance(reply, dict)] == []
    return sarvam, result


# Amounts only in words

def test_a_goal_in_words_is_checked_as_a_goal_and_not_as_a_price():
    sarvam, result = understood("do hazaar bachane hain", wish("set", saving=2000), checks())
    assert result.goal.saving == 200_000 and result.actions == [] and len(sarvam.asked) == 1
    assert not any(key.startswith("amount") for _, asked in sarvam.decided for key in asked)
    assert understood("do hazaar bachane hain", wish("set", saving=200), checks(said=0.1))[1].goal.saving is None


def test_an_amount_that_we_asked_for_needs_less_to_be_believed(store, mine, say):
    say(FakeSarvam(replies=[wish("set", saving=2000), checks()]), "save 2000", "r1")
    second = FakeSarvam(replies=[wish("set", money=9000), checks(said=0.3)])
    assert say(second, "nine thousand", "r2").kind == "saved" and store.goal(mine)[0].money == 900_000
    store.undo(mine, say(second, "nine thousand", "r2").batch_id)
    say(FakeSarvam(replies=[wish("set", saving=2000), checks()]), "save 2000", "r3")
    third = FakeSarvam(replies=[wish("set", money=9000), checks(said=0.29)])
    assert say(third, "nine thousand", "r4").kind == "ask" and store.goal(mine) is None


def test_a_wished_price_in_words_is_never_saved():
    text = "do hazaar ke joote le loon?"
    sarvam, result = understood(text, add("joote", 2000), checks(), add("joote", 2000), ask(WHICH))
    assert result.question == WHICH and result.actions == []
    assert not any(key.startswith("amount") for _, asked in sarvam.decided for key in asked)
    assert understood(text, wish("afford", price=2000, item="joote"), checks())[1].goal.price == 200_000


def test_a_price_in_words_beside_a_goal_is_checked():
    text = "tea dhai sau ki, aur 2000 bachane hain"
    both = wish("set", dict(type="add", item="tea", amount=250), saving=2000)
    sarvam, result = understood(text, both, checks())
    assert result.actions[0].amount_paise == 25_000 and result.goal.saving == 200_000 and len(sarvam.asked) == 1
    low = checks(amount=0.1)
    result = understood(text, both, low, both, ask("Kya 250 rupaye the?"))[1]
    assert result.doubted == {25_000} and result.actions == []


# Two questions that could both be open

@pytest.fixture
def both_open(store, mine, say):
    """We asked how much money there is, and then whether a price in words was 250."""
    say(FakeSarvam(replies=[wish("set", saving=2000), checks()]), "2000 bachane hain", "a1")
    before = open_question(store, mine, NOW)
    low = checks(amount=0.1)
    asked = say(FakeSarvam(replies=[add("tea", 250), low, add("tea", 250), ask("Was it 250?")]), "tea dhai sau", "a2")
    assert asked.question == "Was it 250?"
    return before


def test_yes_is_about_the_price_and_the_goal_is_asked_about_again(store, mine, say, both_open):
    result = say(FakeSarvam(replies=[add("tea", 250), checks()]), "haan", "a3")
    assert [e.amount_paise for e in store.entries(mine, DAY)] == [25_000] and store.goal(mine) is None
    assert result.question == both_open == open_question(store, mine, NOW)
    assert say(FakeSarvam(), "9000", "a4").kind == "saved" and store.goal(mine)[0].money == 900_000


def test_a_bare_number_is_the_price_and_not_the_money(store, mine, say, both_open):
    say(FakeSarvam(replies=[add("tea", 260), checks(paid=0.9)]), "260", "a3")
    assert [e.amount_paise for e in store.entries(mine, DAY)] == [26_000] and store.goal(mine) is None


def test_no_is_about_the_price(store, mine, say, both_open):
    low = checks(amount=0.1)
    result = say(FakeSarvam(replies=[add("tea", 250), low, add("tea", 250), ask("How much?")]), "nahi", "a3")
    assert result.question == "How much?" and store.entries(mine, DAY) == []


def test_a_goal_after_a_price_question_leaves_the_price_alone(store, mine, say):
    low = checks(amount=0.1)
    say(FakeSarvam(replies=[add("tea", 250), low, add("tea", 250), ask("Was it 250?")]), "tea dhai sau", "a1")
    say(FakeSarvam(replies=[wish("set", saving=2000), checks()]), "2000 bachane hain", "a2")
    assert say(FakeSarvam(), "9000", "a3").kind == "saved"
    assert store.entries(mine, DAY) == [] and store.goal(mine)[0].money == 900_000


# A day in a goal is no day of an entry

@pytest.mark.parametrize("text", [
    "tea hata do, kal se 2000 bachane hain", "kal se 2000 bachane hain aur tea hata do", "चाय हटा दो और कल से 2000 बचाने हैं"])
def test_the_day_of_a_goal_is_no_day_of_an_entry(text):
    both = wish("set", dict(type="delete", entry_id=9, said_item="tea" if "tea" in text else "चाय"), saving=2000)
    result = understood(text, both, checks())[1]
    assert result.actions[0].entry_id == 9 and result.goal.saving == 200_000


def test_the_day_of_the_entry_still_counts_beside_a_goal():
    text = "kal wali tea hata do, 2000 bachane hain"
    both = wish("set", dict(type="delete", entry_id=9, said_item="tea"), saving=2000)
    assert understood(text, both, checks(), ask(WHICH))[1].question == WHICH


def test_the_amount_of_a_goal_picks_no_entry():
    big, small = entry("tea", 3, 2000), TEA
    text = "tea hata do, 2000 bachane hain"
    both = wish("set", dict(type="delete", entry_id=3, said_item="tea"), saving=2000)
    assert understood(text, both, checks(), ask(WHICH), entries=[big, small])[1].question == WHICH


def test_a_goal_from_tomorrow_needs_no_more_than_the_goal_check():
    sarvam, result = understood("kal se 2000 bachane hain", wish("set", saving=2000), checks())
    assert result.goal.saving == 200_000 and len(sarvam.asked) == 1


# The gullak as a goal and as a thing

def test_buying_a_gullak_is_an_ordinary_expense():
    sarvam, result = understood("gullak kharida 150", add("gullak", 150))
    assert result.actions and len(sarvam.asked) == 1 and sarvam.decided == []


@pytest.mark.parametrize("reply", [delete("gullak", 5), delete(None, 5)])
def test_the_expense_for_a_gullak_can_be_removed(reply):
    assert understood("gullak wala kharcha hata do", reply, checks(), entries=[BOX, TEA])[1].actions[0].entry_id == 5


def test_a_gullak_that_is_not_listed_never_removes_another_entry():
    reply = delete("gullak", 9)
    low = same(0.05, other=0.95, named=0.3, planned=1, paid=0)
    assert understood("gullak hata do", reply, low, reply, low, ask(WHICH))[1].question == WHICH


@pytest.mark.parametrize("first", [[not_found()], [off_topic(), checks(correction=0.9, named=0.5), off_topic()]])
def test_removing_the_goal_is_not_answered_with_not_in_your_book(store, mine, say, first):
    store.apply(mine, [], "g", SET)
    assert say(FakeSarvam(replies=[*first, wish("remove")]), "gullak hata do").kind == "saved" and store.goal(mine) is None


def test_a_gullak_in_the_book_and_a_goal_are_asked_about(store, mine, say):
    store.apply(mine, [], "g", SET)
    handle(store, FakeSarvam(replies=[add("gullak", 150)]), mine, "gullak kharida 150", "en-IN", "b", NOW)
    assert say(FakeSarvam(replies=[wish("remove")]), "gullak hata do").kind == "ask"
    assert store.goal(mine) and store.entries(mine, DAY)


# Bought, or only asked

BOUGHT = [
    "joote 1500 ke le liye", "जूते 1500 के ले लिए", "জুতো 1500 টাকায় নিলাম", "செருப்பு 1500 ரூபாய்க்கு வாங்கிட்டேன்", "చెప్పులు 1500 కి తీసుకున్నా",
    "बूट 1500 ला घेतले", "બૂટ 1500 ના લઈ લીધા", "ಶೂ 1500 ಕ್ಕೆ ತಗೊಂಡೆ", "ചെരിപ്പ് 1500 രൂപയ്ക്ക് വാങ്ങി", "ਬੂਟ 1500 ਦੇ ਲੈ ਲਏ", "ଜୋତା 1500 ରେ ନେଲି",
    "got shoes for 1500"]
MAY_I = [
    "joote 1500 ke le loon?", "जूते 1500 के ले लूँ", "জুতো 1500 টাকায় নেব", "செருப்பு 1500 ரூபாய்க்கு வாங்கட்டுமா", "చెప్పులు 1500 కి తీసుకోవాలా",
    "बूट 1500 ला घेऊ का", "બૂટ 1500 ના લઈ લઉં", "ಶೂ 1500 ಕ್ಕೆ ತಗೊಳ್ಳಲಾ", "ചെരിപ്പ് 1500 രൂപയ്ക്ക് വാങ്ങട്ടെ", "ਬੂਟ 1500 ਦੇ ਲੈ ਲਵਾਂ", "ଜୋତା 1500 ରେ ନେବି",
    "should I get shoes for 1500"]


@pytest.mark.parametrize("text", BOUGHT)
def test_what_was_bought_is_saved_at_once(text):
    sarvam, result = understood(text, add("x", 1500))
    assert result.actions and sarvam.decided == [] and len(sarvam.asked) == 1


@pytest.mark.parametrize("text", MAY_I)
def test_what_they_only_ask_about_is_never_saved(text):
    assert may_wish(text)
    reply = add("x", 1500)
    for answers in (checks(), DOWN):
        assert understood(text, reply, answers, reply, ask("Which one?"), language="en-IN")[1].actions == []


def test_a_wish_never_turns_into_a_change_unseen():
    text = "tea 45 ki le loon?"
    first, second = wish("afford", price=45, item="tea"), cost("tea", 45, 9)
    assert understood(text, first, checks())[1].actions == []
    result = understood(text, add("tea", 45), checks(other=0.9), second, ask(WHICH))[1]
    assert result.actions == [] and result.question == WHICH


def test_digits_cost_one_call_and_no_check():
    for text, reply in (("chai 40", add("chai", 40)), ("chai 40, auto 120", done(
            dict(type="add", item="chai", amount=40), dict(type="add", item="auto", amount=120)))):
        sarvam, result = understood(text, reply)
        assert result.actions and (len(sarvam.asked), sarvam.decided) == (1, [])
