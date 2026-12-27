"""The savings goal in conversation: setting, changing, removing, asking how it goes and whether something is affordable."""
from datetime import date, datetime, timedelta

import pytest

from app.goals import GoalChange
from app.i18n import LANGUAGES, placeholders, strings
from app.recording import handle, open_question, speakable
from app.rules import INDIA, Action
from app.store import Gone
from tests.fakes import CHAI, FakeSarvam, ask, done, looking, off_topic, same, wish

NOW = datetime(2026, 12, 25, 20, 0, tzinfo=INDIA)
DAY = NOW.date()
SET = GoalChange(DAY, 200_000, 900_000)  # 1000 a day for a week
PLANNED, PAID = {"planned": 1}, {"paid": 1}
SHOES = dict(item="shoes", category="clothes_shopping")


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


def test_the_money_is_asked_for_and_a_bare_number_needs_no_model(store, mine, say):
    sarvam = FakeSarvam(replies=[wish("set", saving=2000), PLANNED])
    first = say(sarvam, "I want to save 2000 this month")
    assert (first.kind, first.question) == ("ask", "How much money do you have in all, to last until 31 December?")
    assert store.goal(mine) is None and open_question(store, mine, NOW) == first.question
    second = say(sarvam, "9,000 rupees.", "r2")
    assert (second.kind, second.changes, second.question) == ("saved", (), None)
    assert second.answer == ("Done. 2000 rupees in the piggy bank by 31 December. "
                             "Until then you can spend 1000 rupees a day.")
    assert len(sarvam.asked) == 1 and speakable(store, mine, NOW) == second.answer
    goal, _ = store.goal(mine)
    assert (goal.first, goal.last, goal.money, goal.saving) == (DAY, date(2026, 12, 31), 900_000, 200_000)
    assert open_question(store, mine, NOW) is None and say(sarvam, "x", "r2") == second
    store.undo(mine, second.batch_id)
    assert store.goal(mine) is None
    with pytest.raises(Gone):
        say(sarvam, "9000", "r2")


def test_both_amounts_at_once_need_no_question(store, mine, say):
    sarvam = FakeSarvam(replies=[wish("set", saving=2000, money=9000), PLANNED])
    assert say(sarvam, "9000 hain, 2000 bachane hain").kind == "saved"
    assert store.goal(mine)[0].money == 900_000 and len(sarvam.asked) == 1


def test_a_question_of_the_model_gives_way_to_the_one_from_code(say):
    reply = wish("set", saving=2000, status="ask", question="Kitne paise hain?")
    assert "in all" in say(FakeSarvam(replies=[reply, PLANNED]), "save 2000").question


def test_a_longer_answer_is_joined_with_what_was_said_before(store, mine, say):
    sarvam = FakeSarvam(replies=[wish("set", saving=2000), PLANNED, wish("set", money=9000), PLANNED])
    say(sarvam, "save 2000")
    assert say(sarvam, "I have about 9000 with me", "r2").kind == "saved"
    assert store.goal(mine)[0].saving == 200_000


@pytest.mark.parametrize("money", [2000, 1500, 2006])
def test_a_goal_that_leaves_nothing_to_live_on_is_asked_about_again(store, mine, say, money):
    sarvam = FakeSarvam(replies=[wish("set", saving=2000), PLANNED])
    say(sarvam, "save 2000")
    again = say(sarvam, str(money), "r2")
    assert again.kind == "ask" and "How much do you want to save?" in again.question
    assert store.goal(mine) is None
    assert say(sarvam, "500", "r3").kind == "saved" and store.goal(mine)[0].saving == 50_000
    assert store.goal(mine)[0].money == money * 100


def test_the_questions_end_after_three(store, mine, say):
    sarvam = FakeSarvam(replies=[wish("set")])
    kinds = [say(sarvam, text, f"r{n}").kind for n, text in enumerate(("I want to save", "5000", "3000", "4000"))]
    assert kinds == ["ask", "ask", "ask", "gave_up"] and store.goal(mine) is None


def test_an_expense_first_is_saved_at_the_usual_cost_and_the_question_stays(store, mine, say):
    sarvam = FakeSarvam(replies=[wish("set", saving=2000), PLANNED, done(CHAI)])
    first = say(sarvam, "save 2000")
    second = say(sarvam, "chai 40", "r2")
    assert (second.kind, second.question, len(second.changes)) == ("ask", first.question, 1)
    assert (len(sarvam.asked), len(sarvam.decided)) == (2, 1) and "chai" not in str(store.get_talk(mine))
    assert say(sarvam, "9000", "r3").kind == "saved" and store.goal(mine)[1] == {}


def test_the_question_does_not_stay_for_ever(store, mine, say):
    sarvam = FakeSarvam(replies=[wish("set", saving=2000), PLANNED, *[done(CHAI)] * 3])
    kinds = [say(sarvam, text, f"r{n}").kind for n, text in enumerate(("save 2000", *["chai 40"] * 3))]
    assert kinds == ["ask", "ask", "ask", "saved"] and open_question(store, mine, NOW) is None


@pytest.mark.parametrize("text,replies", [("rehne do", []), ("no", []), ("I do not want that now", [wish("remove")])])
def test_never_mind_ends_the_question_and_keeps_the_goal_there_is(store, mine, say, text, replies):
    store.apply(mine, [], "g", GoalChange(DAY, 50_000, 900_000))
    sarvam = FakeSarvam(replies=[wish("set", saving=8999), PLANNED, *replies])
    assert say(sarvam, "save 8999").kind == "ask"
    result = say(sarvam, text, "r2")
    assert (result.kind, result.answer, result.batch_id) == ("answered", "All right, we'll leave it.", None)
    assert open_question(store, mine, NOW) is None and store.goal(mine)[0].saving == 50_000


def test_removing_the_gullak_asks_which_when_one_was_bought(store, mine, say):
    store.apply(mine, [Action("add", None, "gullak", 15_000, "home_items", DAY)], "a")
    store.apply(mine, [], "g", SET)
    sarvam = FakeSarvam(replies=[wish("remove"), wish("remove")])
    first = say(sarvam, "gullak hata do")
    assert first.question == "Do you mean your savings goal, or this expense: gullak?" and store.goal(mine)
    assert say(sarvam, "the goal", "r2").kind == "saved" and store.goal(mine) is None
    assert len(store.entries(mine, DAY)) == 1


def test_the_bought_gullak_can_be_the_one(store, mine, say):
    entry = store.apply(mine, [Action("add", None, "gullak", 15_000, "home_items", DAY)], "a")[1][0].after
    store.apply(mine, [], "g", SET)
    delete = done(dict(type="delete", entry_id=entry.id, said_item="gullak"))
    sarvam = FakeSarvam(replies=[wish("remove"), delete, same(1)])
    say(sarvam, "gullak hata do")
    assert say(sarvam, "the gullak I bought", "r2").changes and store.goal(mine) and store.entries(mine, DAY) == []


def test_what_can_still_be_spent_after_a_day_that_is_over(store, mine, say):
    store.apply(mine, [], "g", SET)
    spend(store, mine, 3000)
    result = say(FakeSarvam(replies=[wish("set", saving=1000), PLANNED]), "save 1000 only")
    assert "spend 833 rupees a day" in result.answer


def test_an_expense_beside_the_goal_is_saved_at_once(store, mine, say):
    sarvam = FakeSarvam(replies=[wish("set", CHAI, saving=2000), PLANNED])
    first = say(sarvam, "chai 40, and I want to save 2000")
    assert first.kind == "ask" and len(first.changes) == 1
    second = say(sarvam, "9000", "r2")
    assert second.kind == "saved" and store.goal(mine)[1] == {} and len(store.entries(mine, DAY)) == 1
    assert "chai" not in str(store.get_talk(mine))


def test_the_talk_after_a_saved_expense_is_about_the_goal_alone(store, mine, say):
    say(FakeSarvam(replies=[wish("set", CHAI, saving=2000), PLANNED]), "chai 40, and I want to save 2000")
    assert "chai" not in str(store.get_talk(mine)) and "2000" in str(store.get_talk(mine))


def test_an_ordinary_expense_costs_one_request_also_with_a_goal(store, mine, say):
    store.apply(mine, [], "g", SET)
    sarvam = FakeSarvam(replies=[done(CHAI)])
    assert say(sarvam, "chai 40").changes
    assert (len(sarvam.asked), sarvam.decided, sarvam.named, sarvam.spoken) == (1, [], [], [])


def test_changing_only_the_saving(store, mine, say):
    store.apply(mine, [], "g", SET)
    spend(store, mine, 300)
    result = say(FakeSarvam(replies=[wish("set", saving=5500), PLANNED]), "make it 5500 to save")
    goal, days = store.goal(mine)
    assert result.kind == "saved" and (goal.saving, goal.money, days) == (550_000, 900_000, {DAY: 30_000})
    assert "500 rupees a day" in result.answer


def test_new_money_starts_the_goal_anew(store, mine, say):
    store.apply(mine, [], "g", SET)
    spend(store, mine, 300)
    say(FakeSarvam(replies=[wish("set", money=5000), PLANNED]), "I have only 5000 left, for my goal")
    goal, days = store.goal(mine)
    assert (goal.saving, goal.money, days) == (200_000, 500_000, {})


def test_removing_and_undoing_it(store, mine, say):
    store.apply(mine, [], "g", SET)
    result = say(FakeSarvam(replies=[wish("remove")]), "remove my piggy bank")
    assert result.kind == "saved" and store.goal(mine) is None and "taken away" in result.answer
    store.undo(mine, result.batch_id)
    assert store.goal(mine)[0].saving == 200_000


@pytest.mark.parametrize("kind", ["remove", "status"])
def test_without_a_goal_there_is_an_invitation(say, kind):
    result = say(FakeSarvam(replies=[wish(kind)]), "how is my piggy bank")
    assert (result.kind, result.batch_id) == ("answered", None) and "I want to save 2000" in result.answer


@pytest.mark.parametrize("spent,later,said", [
    (0, 0, "Your piggy bank is new. The first money goes in tomorrow. 1000 rupees left for today."),
    (300, 3, "Going by your book, there are 1000 of 2000 rupees in your piggy bank. 1675 rupees left for today."),
    (7600, 3, "The spending money until 31 December is used up. 1400 rupees of your savings are still safe."),
    (9000, 3, "The money you had until 31 December is used up."),
    (300, 7, "You did it! Going by your book, all 2000 rupees stayed in the piggy bank. Shall we fill it again this month? "
             "Tell me how much you want to save."),
    (7600, 7, "Going by your book, 1400 of 2000 rupees stayed in the piggy bank. That is a good start. Shall we fill it again this month? "
              "Tell me how much you want to save."),
    (9500, 7, "Nothing stayed in the piggy bank this time. Never mind, a new month is a new start. "
              "Shall we fill it again this month? Tell me how much you want to save.")])
def test_how_it_is_going(store, mine, say, spent, later, said):
    store.apply(mine, [], "g", SET)
    if spent:
        spend(store, mine, spent)
    result = say(FakeSarvam(replies=[wish("status")]), "how is my piggy bank", now=NOW + timedelta(later))
    assert (result.kind, result.answer) == ("answered", said)


@pytest.mark.parametrize("price,category,said", [
    (400, "clothes_shopping", "Yes, you can. After that, 600 rupees are left for today."),
    (400, "health", "After that, 600 rupees are left for today."),
    (400, None, "After that, 600 rupees are left for today."),
    (4000, "clothes_shopping", "You can, but it will be a little tight. After that, it is 500 rupees a day until 31 December."),
    (4000, "school_tuition", "After that, it is 500 rupees a day until 31 December."),
    (7000, "trips", "Better not this time. After that, nothing is left to spend until 31 December."),
    (5600, "clothes_shopping", "Better not this time. After that, it is 233 rupees a day until 31 December."),
    (5600, "health", "After that, it is 233 rupees a day until 31 December."),
    (9000, "health", "After that, nothing of your savings is left."),
    (7600, "clothes_shopping", "Not without breaking the piggy bank. That would take 600 rupees out of it."),
    (7600, "health", "After that, 1400 rupees of your savings are still safe."),
    (9500, "clothes_shopping", "That is 500 rupees more than you have until 31 December."),
    (9500, "health", "That is 500 rupees more than you have until 31 December.")])
def test_can_i_afford_it(store, mine, say, price, category, said):
    store.apply(mine, [], "g", SET)
    result = say(FakeSarvam(replies=[wish("afford", price=price, item="it", category=category)]), f"can I spend {price} on it")
    assert (result.kind, result.answer, result.changes, result.batch_id) == ("answered", said, (), None)
    assert store.entries(mine, DAY) == [] and speakable(store, mine, NOW) == said


def test_an_own_category_gets_only_numbers(store, mine, say):
    store.apply(mine, [Action("add", None, "beer", 100, "Daaru", DAY, True)], "a")
    store.save_names(mine, "en-IN", {"Daaru": "Alcohol"}, 1)
    store.apply(mine, [], "g", SET)
    sarvam = FakeSarvam(replies=[wish("afford", price=7600, item="Alcohol", category="Alcohol")])
    result = say(sarvam, "can I spend 7600 on Alcohol")
    assert result.answer == "After that, 1400 rupees of your savings are still safe." and result.changes == ()


def test_the_price_is_asked_for(store, mine, say):
    store.apply(mine, [], "g", SET)
    sarvam = FakeSarvam(replies=[wish("afford", **SHOES)])
    assert say(sarvam, "can I buy shoes").question == "How much does it cost?"
    result = say(sarvam, "400", "r2")
    assert result.answer.startswith("Yes, you can.") and store.entries(mine, DAY) == [] and len(sarvam.asked) == 1


@pytest.mark.parametrize("price,said", [
    (1000, "On everyday things you spend about 200 rupees a day. This is about 5 days of that."),
    (250, "This is about as much."), (90, "This is less than that.")])
def test_without_a_goal_it_is_compared_with_what_they_usually_spend(store, mine, say, price, said):
    for ago in range(20):
        spend(store, mine, 200, f"s{ago}", day=DAY - timedelta(ago))
    spend(store, mine, 9000, "ill", "health")
    result = say(FakeSarvam(replies=[wish("afford", price=price, **SHOES)]), f"can I spend {price} on shoes")
    assert said in result.answer and result.answer.endswith("tell you exactly.")


@pytest.mark.parametrize("days", [0, 5, 13])
def test_a_young_book_does_not_say_what_is_usual(store, mine, say, days):
    for ago in range(days):
        spend(store, mine, 200, f"s{ago}", day=DAY - timedelta(ago))
    result = say(FakeSarvam(replies=[wish("afford", price=1500, **SHOES)]), "can I spend 1500 on shoes")
    assert result.answer.startswith("I can't say that for sure yet.") and "save this month" in result.answer


def test_an_expense_and_a_question_count_together(store, mine, say):
    store.apply(mine, [], "g", SET)
    result = say(FakeSarvam(replies=[wish("status", CHAI)]), "chai 40, how much is left for my piggy bank")
    assert result.kind == "saved" and "960 rupees left for today" in result.answer


def test_a_question_about_spending_beside_it(store, mine, say):
    store.apply(mine, [], "g", SET)
    today = looking(DAY.isoformat(), DAY.isoformat())
    both = wish("status", lookup=today)
    result = say(FakeSarvam(replies=[both]), "how much today, and my piggy bank")
    assert "1000 rupees left" in result.answer and "I see no expenses" in result.answer


def test_an_answer_is_not_spoken_once_it_is_out_of_date(store, mine, say):
    store.apply(mine, [], "g", SET)
    say(FakeSarvam(replies=[wish("status")]), "how is my piggy bank")
    spend(store, mine, 100)
    assert speakable(store, mine, NOW) is None


def test_a_cancelled_turn_sets_no_goal(store, mine, say):
    class Cancelled(FakeSarvam):
        def ask(self, *args):
            store.clear_talk(mine)
            return super().ask(*args)

    with pytest.raises(Gone):
        say(Cancelled(replies=[wish("set", saving=2000, money=9000), PLANNED]), "9000, save 2000")
    assert store.goal(mine) is None


def test_the_question_stays_open_after_something_off_topic(store, mine, say):
    sarvam = FakeSarvam(replies=[wish("set", saving=2000), PLANNED, off_topic(), {"correction": 0, "named": 0}, {"unrelated": 1, "advice": 0, "read": 0}, off_topic(), off_topic()])
    say(sarvam, "save 2000")
    assert "in all" in say(sarvam, "what is the weather", "r2").question
    assert say(sarvam, "9000", "r3").kind == "saved"


def test_a_question_of_another_kind_takes_no_bare_number(store, mine, say):
    sarvam = FakeSarvam(replies=[ask("Kitna?"), done({**CHAI, "amount": 40})])
    say(sarvam, "chai li")
    assert say(sarvam, "40", "r2").changes and len(sarvam.asked) == 2


GOAL_TEXTS = [key for key in strings("en-IN") if key.startswith("goal_") or key == "err_goal_too_big"]


@pytest.mark.parametrize("language", LANGUAGES)
def test_every_language_has_the_same_gaps_and_no_english(language):
    words, english = strings(language), strings("en-IN")
    assert len(GOAL_TEXTS) == 45
    for key in GOAL_TEXTS:
        assert sorted(placeholders(words[key])) == sorted(placeholders(english[key])), key
        bare = words[key].format(**{name: "" for name in placeholders(words[key])})
        assert language == "en-IN" or not any("a" <= char.lower() <= "z" for char in bare), key


@pytest.mark.parametrize("language", LANGUAGES)
@pytest.mark.parametrize("price", [400, 4000, 7600, 9500])
def test_every_answer_is_short_enough_to_be_spoken(store, mine, say, language, price):
    store.apply(mine, [], "g", GoalChange(DAY, 20_000_000, 90_000_000))
    for request, reply in ((f"a{price}", wish("afford", price=price * 100, **SHOES)), ("s", wish("status"))):
        assert len(say(FakeSarvam(replies=[reply]), f"can I spend {price * 100}", request, language=language).answer) < 250
