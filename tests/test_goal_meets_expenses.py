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


# Amounts left out of a goal

@pytest.mark.parametrize("text", [
    "Could I buy a lamp for 675?", "६७५ रुपये का दीपक ले लूँ?", "৬৭৫ টাকায় বাতি কিনতে পারি?"])
def test_the_price_left_out_of_a_wish(store, mine, say, text):
    store.apply(mine, [], "g", SET)
    result = say(FakeSarvam(replies=[wish("afford", item="lamp"), checks(said=0.7)]), text)
    assert result.kind == "answered" and "325 rupees" in result.answer
    assert result.batch_id is None and store.entries(mine, DAY) == []


@pytest.mark.parametrize("text", [
    "Of my 8,400 I want to put aside 1700", "I have eighty-four hundred and want to save 1700",
    "నా దగ్గర ౮౪౦౦ ఉన్నాయి, ౧౭౦౦ దాచాలి", "૧૭૦૦ બચાવવા છે, મારી પાસે ૮૪૦૦ છે"])
def test_the_saving_left_out_beside_the_money(store, mine, say, text):
    result = say(FakeSarvam(replies=[wish("set", money=8400), checks(said=0.7)]), text)
    assert result.kind == "saved" and store.entries(mine, DAY) == []
    goal, _ = store.goal(mine)
    assert (goal.money, goal.saving) == (840_000, 170_000)


@pytest.mark.parametrize("text,chance", [
    ("Can I buy 2 shirts for 800?", 1), ("Can I buy 2 shirts?", 0.1), ("Can I buy it on the 28th?", 0.1),
    ("Can I get an iPhone 15?", 0.1), ("Should I buy a desk?", 1), ("Can I spend 0 on it?", 1),
    ("Can I spend 99999999 on it?", 1), ("Can I buy it for 2000 no, 3000?", 1)])
def test_no_clear_price_means_a_question(store, mine, say, text, chance):
    result = say(FakeSarvam(replies=[wish("afford"), checks(said=chance)]), text)
    assert result.question == "How much does it cost?" and store.entries(mine, DAY) == []


@pytest.mark.parametrize("text", [
    "I have 3000 and want to save", "I have 2000 no, 3000", "I have 3000 and want to save 500 or 600",
    "I have 3000 and want to save 3000"])
def test_no_second_amount_for_the_saving(store, mine, say, text):
    result = say(FakeSarvam(replies=[wish("set", money=3000), checks()]), text)
    assert result.kind == "ask" and "save" in result.question
    assert store.goal(mine) is None and store.entries(mine, DAY) == []


@pytest.mark.parametrize("check", [checks(said=0.69), DOWN])
def test_even_in_an_answer_a_missing_price_needs_a_clear_yes(store, mine, say, check):
    first = say(FakeSarvam(replies=[wish("afford")]), "Can I buy a fan?")
    sarvam = FakeSarvam(replies=[wish("afford"), check])
    result = say(sarvam, "Can I get it for 780?", "r2")
    assert result.question == first.question and store.entries(mine, DAY) == []
    state, questions = sarvam.decided[-1]
    assert state == {"message": "Can I get it for 780?"} and "780" in questions["said_price"]


def test_only_the_latest_message_can_supply_a_missing_price():
    talk = [{"role": "user", "content": "I have 5000"}]
    result = understood("Should I buy a fan?", wish("afford"), checks(), talk=talk)[1]
    assert result.goal.price is None and result.actions == []


def test_a_price_is_not_taken_from_an_add_even_when_the_add_is_dropped():
    both = wish("afford", dict(type="add", item="tea", amount=40), item="tea")
    result = understood("tea 40, can I buy more tea?", both, checks())[1]
    assert result.goal.price is None and result.actions == []


def test_a_second_number_must_be_confirmed_as_savings():
    result = understood("I have 3000 for 10 days", wish("set", money=3000), checks(said=0.69))[1]
    assert result.goal.saving is None and result.actions == []


@pytest.mark.parametrize("goal,text", [
    (wish("afford", dict(type="add", item="tea", amount=40)), "tea 40, can I buy a fan?"),
    (wish("set", dict(type="add", item="tea", amount=40), money=5000), "tea 40, I have 5000 to last me")])
def test_a_purchase_cannot_supply_a_missing_goal_amount(goal, text):
    result = understood(text, goal, checks(paid=1), entries=())[1]
    assert result.goal.price is result.goal.saving is None and [a.item for a in result.actions] == ["tea"]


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
    text = "tea dhaayi sou ki, aur 2000 bachane hain"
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
    asked = say(FakeSarvam(replies=[add("tea", 250), low, add("tea", 250), ask("Was it 250?")]), "tea dhaayi sou", "a2")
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
    say(FakeSarvam(replies=[add("tea", 250), low, add("tea", 250), ask("Was it 250?")]), "tea dhaayi sou", "a1")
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


@pytest.mark.parametrize("answer,item", [
    ("rehne do", "tea"), ("leave it", "tea"), ("can I buy boots for 250?", "boots"),
    ("haan", "boots"), ("हाँ, 250 का बैग लूँ क्या", "bag"), ("না", "tea")])
def test_only_yes_to_this_purchase(store, mine, say, both_open, answer, item):
    proposed = add(item, 250)
    fake = FakeSarvam(replies=[proposed, checks(paid=0), proposed, ask("Did you buy it?")])
    result = say(fake, answer, "a3")
    assert not result.changes and not store.entries(mine, DAY)


@pytest.mark.parametrize("both", [False, True])
def test_hold_both_gullaks(store, mine, say, both):
    store.apply(mine, [], "g", SET)
    say(FakeSarvam(replies=[add("gullak", 150)]), "gullak kharida 150", "box")
    box, = store.entries(mine, DAY)
    remove = dict(type="delete", entry_id=box.id, said_item="gullak")
    reply = wish("remove", remove) if both else done(remove)
    result = say(FakeSarvam(replies=[reply, checks()]), "gullak hata do")
    assert not result.changes and store.goal(mine) and store.entries(mine, DAY) == [box]
    assert result.kind == "ask" and "savings goal" in result.question


def test_another_gullak_question_does_not_resolve_the_first(store, mine, say):
    store.apply(mine, [], "g", SET)
    say(FakeSarvam(replies=[add("gullak", 150)]), "gullak 150", "box")
    fake = FakeSarvam(replies=[wish("remove"), wish("remove")])
    first = say(fake, "remove my piggy bank")
    assert say(fake, "which one?", "again").question == first.question
    assert store.goal(mine) and store.entries(mine, DAY)


@pytest.mark.parametrize("reply", [
    delete("tea", 9), cost("tea", 45, 9), done(dict(type="change", entry_id=9, item="coffee", said_item="tea")),
    wish("remove"), wish("afford", dict(type="delete", entry_id=9, said_item="tea"), price=45)])
def test_retry_cannot_invent_an_edit(reply):
    review = [] if reply == wish("remove") else [checks(correction=0)]
    fake = FakeSarvam(replies=[add("tea", 45), checks(), reply, *review, ask(WHICH)])
    result = interpret(fake, "Can I buy tea for 45", "en-IN", [TEA], [], {}, [], TODAY)
    assert result.question and not result.actions and not result.goal


@pytest.mark.parametrize("text", [
    "May I buy boots for 1500?", "May we get tickets for 1500", "Could we spend 1500 on books",
    "१५०० के जूते लूँ क्या", "मैं १५०० की घड़ी लूं", "১৫০০ দিয়ে ঘড়ি কিনতে পারি", "१५०० चा कोट घेऊ का",
    "1500 ரூபாய்க்கு கடிகாரம் வாங்கலாமா", "1500 രൂപയ്ക്ക് ബാഗ് വാങ്ങാമോ"])
def test_possible_purchase_during_an_outage(text):
    reply = add("boots", 1500)
    fake = FakeSarvam(replies=[reply, DOWN, reply, ask("Did you buy it?")])
    result = interpret(fake, text, "en-IN", [], [], {}, [], TODAY)
    assert not result.actions and result.question


@pytest.mark.parametrize("text", ["I bought boots for 1500", "I paid 1500 for boots", "बूट १५०० में खरीदे"])
def test_payment_needs_no_check(text):
    fake = FakeSarvam(replies=[add("boots", 1500), DOWN])
    assert interpret(fake, text, "en-IN", [], [], {}, [], TODAY).actions
    assert len(fake.asked) == 1 and not fake.decided


def test_a_fresh_wish_can_be_answered_after_a_price_question(store, mine, say, both_open):
    fake = FakeSarvam(replies=[add("bag", 250), checks(paid=0), wish("afford", item="bag", price=250)])
    result = say(fake, "May I buy a bag for 250?", "a3")
    assert result.kind == "answered" and not result.changes and not store.entries(mine, DAY)


def test_leave_it_cancels_the_price_without_a_model(store, mine, say, both_open):
    result = say(FakeSarvam(), "rehne do", "a3")
    assert not result.changes and not store.entries(mine, DAY)


def test_buying_a_box_cannot_remove_the_goal_on_retry(store, mine, say):
    store.apply(mine, [], "g", SET)
    fake = FakeSarvam(replies=[wish("status"), checks(paid=1), wish("remove"), ask("Did you buy a box?")])
    result = say(fake, "I bought a gullak for 150")
    assert result.question and store.goal(mine) and not result.changes


def test_yes_cannot_confirm_a_price_we_never_asked(store, mine, say):
    reply = add("tea", 250)
    fake = FakeSarvam(replies=[reply, checks(amount=0), reply, ask("How much was the tea?")])
    assert say(fake, "tea dhaayi sou").question
    result = say(FakeSarvam(replies=[reply, checks(), ask("Was that 250?")]), "yes", "answer")
    assert not result.changes and not store.entries(mine, DAY)
