"""Wanting to save, asking how the month stands and whether something is affordable, in conversation. No amount alone sets
anything: it leads to what the habits could free and to what it is for."""
from datetime import datetime, timedelta

import pytest

from app.i18n import LANGUAGES, LATIN_LETTERS, placeholders, strings
from app.recording import handle, open_question, speakable
from app.rules import INDIA, Action
from tests.fakes import CHAI, FakeSarvam, ask, done, looking, wish
from tests.old_limit import limit_of, set_limit

NOW = datetime(2026, 12, 25, 20, 0, tzinfo=INDIA)
DAY = NOW.date()
PLANNED = {"planned": 1}
SHOES = dict(item="shoes", category="clothes_shopping")
# "I want to save 2,000 this month", in each language.
SAVE = {"en-IN": "I want to save 2,000 this month", "hi-Latn-IN": "is mahine 2000 bachane hain", "hi-IN": "इस महीने 2000 बचाने हैं", "bn-IN": "এ মাসে 2000 টাকা জমাতে চাই",
        "ta-IN": "இந்த மாசம் 2000 சேமிக்கணும்", "te-IN": "ఈ నెల 2000 దాచాలి", "mr-IN": "या महिन्यात 2000 वाचवायचे आहेत",
        "gu-IN": "આ મહિને 2000 બચાવવા છે", "kn-IN": "ಈ ತಿಂಗಳು 2000 ಉಳಿಸಬೇಕು", "ml-IN": "ഈ മാസം 2000 ലാഭിക്കണം",
        "pa-IN": "ਇਸ ਮਹੀਨੇ 2000 ਬਚਾਉਣੇ ਹਨ", "od-IN": "ଏହି ମାସ 2000 ସଞ୍ଚିବି"}


@pytest.fixture
def mine(store):
    return store.create_visitor("en-IN")[1]


@pytest.fixture
def say(store, mine):
    def run(sarvam, text, request="r1", now=NOW, language="en-IN"):
        return handle(store, sarvam, mine, text, language, request, now)
    return run


def spend(store, mine, rupees, request="s", category="fuel", day=DAY):
    store.apply(mine, [Action("add", None, "petrol", rupees * 100, category, day)], request)


def habit(store, mine):
    """Three weeks of milk and a Swiggy every other day."""
    rows = [Action("add", None, "milk", 3400, "milk_dairy", DAY - timedelta(n)) for n in range(21)]
    rows += [Action("add", None, "Swiggy", 30000, "eating_out", DAY - timedelta(n)) for n in range(0, 21, 2)]
    store.apply(mine, rows, "habit")


@pytest.mark.parametrize("language", LANGUAGES)
def test_wanting_to_save_leads_to_the_habit_and_asks_what_it_is_for(store, mine, say, language):
    habit(store, mine)
    words, before = strings(language), len(store.entries(mine, DAY - timedelta(30)))
    result = say(FakeSarvam(replies=[wish("set", saving=2000), PLANNED]), SAVE[language], language=language)
    assert (result.kind, result.batch_id, result.changes) == ("ask", None, ())
    assert "Swiggy" in result.answer and result.question == words["habits_question"] and result.habit
    assert not store.pots(mine, DAY) and limit_of(store, mine) is None
    assert len(store.entries(mine, DAY - timedelta(30))) == before


@pytest.mark.parametrize("language", LANGUAGES)
def test_a_young_book_says_so_and_still_asks_what_it_is_for(store, mine, say, language):
    words = strings(language)
    result = say(FakeSarvam(replies=[wish("set", saving=2000), PLANNED]), SAVE[language], language=language)
    assert (result.kind, result.answer, result.question) == ("ask", words["hpage_detail"], words["pots_name"])
    assert not store.pots(mine, DAY) and not store.entries(mine, DAY)


def test_the_answer_makes_a_named_goal(store, mine, say):
    say(FakeSarvam(replies=[wish("set", saving=2000), PLANNED]), "I want to save 2000 this month")
    result = say(FakeSarvam(), "60,000 for a new phone", "r2")
    assert result.kind == "saved" and store.pots(mine, DAY)[0].target == 6_000_000


def test_after_the_habit_a_name_and_an_amount_make_the_goal(store, mine, say):
    habit(store, mine)
    say(FakeSarvam(replies=[wish("set", saving=2000), PLANNED]), "I want to save 2000 this month")
    assert say(FakeSarvam(), "a phone, 20,000", "r2").kind == "saved"
    assert store.pots(mine, DAY)[0].target == 2_000_000


def test_money_said_beside_it_sets_nothing_either(store, mine, say):
    result = say(FakeSarvam(replies=[wish("set", saving=2000, money=9000), PLANNED]), "9000 hain, 2000 bachane hain")
    assert result.kind == "ask" and not result.batch_id and limit_of(store, mine) is None


@pytest.mark.parametrize("text", ["rehne do", "no"])
def test_never_mind_ends_the_question(store, mine, say, text):
    say(FakeSarvam(replies=[wish("set", saving=2000), PLANNED]), "save 2000")
    result = say(FakeSarvam(), text, "r2")
    assert (result.kind, result.answer) == ("answered", "All right, we'll leave it.")
    assert open_question(store, mine, NOW) is None and not store.pots(mine, DAY)


def test_an_expense_beside_the_wish_is_saved_at_once(store, mine, say):
    result = say(FakeSarvam(replies=[wish("set", CHAI, saving=2000), PLANNED]), "chai 40, and I want to save 2000")
    assert result.kind == "saved" and len(result.changes) == 1 and "40 rupees" in result.answer
    assert len(store.entries(mine, DAY)) == 1 and limit_of(store, mine) is None


def test_removing_the_box_asks_which_when_one_was_bought_and_there_is_a_goal(store, mine, say):
    store.apply(mine, [Action("add", None, "gullak", 15_000, "home_items", DAY)], "a")
    assert say(FakeSarvam(), "60,000 for a new phone", "p").kind == "saved"
    first = say(FakeSarvam(replies=[wish("remove")]), "gullak hata do", "r2")
    assert first.question == "Do you mean your savings goal, or this expense: gullak?"
    assert len(store.entries(mine, DAY)) == 1 and store.pots(mine, DAY)


@pytest.mark.parametrize("language", LANGUAGES)
def test_what_can_still_be_spent_is_answered_from_the_book(store, mine, say, language):
    words = strings(language)
    spend(store, mine, 300)
    spend(store, mine, 900, "last", day=DAY.replace(month=11))
    result = say(FakeSarvam(replies=[wish("status")]), "how much can I still spend", language=language)
    assert result.answer.replace(" ", "").lower() == words["spent_total"].format(
        period=words["period_this_month"], total=300).replace(" ", "").lower()


def test_with_a_goal_it_says_how_far_that_is(store, mine, say):
    spend(store, mine, 300)
    say(FakeSarvam(), "60,000 for a new phone", "p")
    answer = say(FakeSarvam(replies=[wish("status")]), "how much can I still spend").answer
    assert "300 rupees" in answer and "60000 rupees to go" in answer


def test_nothing_counts_with_a_limit_from_before(store, mine, say):
    without = say(FakeSarvam(replies=[wish("status")]), "how much can I still spend", "a").answer
    set_limit(store, mine, DAY)
    assert say(FakeSarvam(replies=[wish("status")]), "how much can I still spend", "b").answer == without
    before = limit_of(store, mine)
    result = say(FakeSarvam(replies=[wish("remove")]), "remove my limit", "c")
    assert result.kind == "answered" and limit_of(store, mine) == before


def test_the_price_is_asked_for(store, mine, say):
    sarvam = FakeSarvam(replies=[wish("afford", **SHOES)])
    assert say(sarvam, "can I buy shoes").question == "How much does it cost?"
    result = say(sarvam, "400", "r2")
    assert result.kind == "answered" and store.entries(mine, DAY) == [] and len(sarvam.asked) == 1


@pytest.mark.parametrize("price,said", [
    (1000, "On everyday things you spend about 200 rupees a day. This is about 5 days of that."),
    (250, "This is about as much."), (90, "This is less than that.")])
def test_without_a_goal_it_is_compared_with_what_they_usually_spend(store, mine, say, price, said):
    for ago in range(20):
        spend(store, mine, 200, f"s{ago}", day=DAY - timedelta(ago))
    spend(store, mine, 9000, "ill", "health")
    result = say(FakeSarvam(replies=[wish("afford", price=price, **SHOES)]), f"can I spend {price} on shoes")
    assert result.answer.endswith(said)


@pytest.mark.parametrize("days", [0, 5, 13])
def test_a_young_book_does_not_say_what_is_usual(store, mine, say, days):
    for ago in range(days):
        spend(store, mine, 200, f"s{ago}", day=DAY - timedelta(ago))
    result = say(FakeSarvam(replies=[wish("afford", price=1500, **SHOES)]), "can I spend 1500 on shoes")
    assert result.answer.startswith("I can't say that for sure yet.") and "two weeks" in result.answer


def test_an_expense_and_a_question_count_together(store, mine, say):
    result = say(FakeSarvam(replies=[wish("status", CHAI), {"paid": 1}]), "chai 40, how much can I still spend")
    assert result.kind == "saved" and "40 rupees" in result.answer


def test_a_question_about_spending_beside_it(store, mine, say):
    both = wish("status", lookup=looking(DAY.isoformat(), DAY.isoformat()))
    result = say(FakeSarvam(replies=[both]), "how much today, and how much can I still spend")
    assert "this month" in result.answer.lower() and "I see no expenses" in result.answer


def test_an_answer_is_not_spoken_once_it_is_out_of_date(store, mine, say):
    say(FakeSarvam(replies=[wish("status")]), "how much can I still spend")
    spend(store, mine, 100)
    assert speakable(store, mine, NOW) is None


def test_a_question_of_another_kind_takes_no_bare_number(store, mine, say):
    sarvam = FakeSarvam(replies=[ask("Kitna?"), done({**CHAI, "amount": 40})])
    say(sarvam, "chai li")
    assert say(sarvam, "40", "r2").changes and len(sarvam.asked) == 2


@pytest.mark.parametrize("language", LANGUAGES)
def test_every_language_has_the_same_gaps_and_no_english(language):
    words, english = strings(language), strings("en-IN")
    for key in [key for key in english if key.startswith("goal_")]:
        assert sorted(placeholders(words[key])) == sorted(placeholders(english[key])), key
        bare = words[key].format(**{name: "" for name in placeholders(words[key])})
        assert language in LATIN_LETTERS or not any("a" <= char.lower() <= "z" for char in bare), key


def test_asking_where_to_save_is_told_apart_from_how_much_is_left():
    """Heard live in 11 languages: "Is there anywhere I could cut down?" was answered with what was spent this month."""
    from app import goal_words
    rules = " ".join(" ".join(v.split()) for v in vars(goal_words).values() if isinstance(v, str))
    assert "cut down or spend less" in rules and 'the outer status is then "chat"' in rules
