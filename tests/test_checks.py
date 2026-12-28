"""Amounts and dates are saved only when they were said."""
import json
from datetime import date

import pytest

from app.interpret import NotUnderstood, interpret
from app.number_words import said_in_words
from app.speech import spoken_numbers
from app.store import Entry
from tests.fakes import FakeSarvam, ask, done

TODAY = date(2026, 12, 25)
ENTRIES = [Entry(7, 1, "auto", 12000, "local_travel", TODAY, False, 1),
           Entry(1, 1, "chai", 4000, "chai_snacks", TODAY, False, 1)]
WHAT = "Kitna?"


def said(text, *replies, talk=()):
    """Runs one sentence. Every reply prepared must be used."""
    sarvam = FakeSarvam(replies=list(replies))
    result = interpret(sarvam, text, "hi-IN", ENTRIES, [], {}, list(talk), TODAY)
    assert sarvam.replies == []
    return sarvam, result


def adds(*pairs, **more):
    return done(*[dict(type="add", item=item, amount=amount, **more) for item, amount in pairs])


def saved(result):
    return [(action.item, action.amount_paise / 100) for action in result.actions]


@pytest.mark.parametrize("text,values", [
    ("chai 40, samosa 35", [40, 35]), ("₹1,500 ka saman", [1500]), ("1,00,000 diye", [100000]),
    ("chai 10,auto 20", [10, 20]), ("12.50 ka paan", [12.5]), ("सब्ज़ी १२० की", [120]),
    ("২৫০ টাকা", [250]), ("2 lakh fees", [200000]), ("1.5 लाख", [150000]), ("10 हज़ार", [10000]),
    ("5k ka phone", [5000]), ("2 kg aloo", [2]), ("2 hazaar 500", [2500]), ("dedh sau", []),
    ("2 hazaar rupaye 500 gram", [2000, 500]), ("2 hazaar ₹500", [2000, 500])])
def test_spoken_numbers(text, values):
    assert [max(n.values) for n in spoken_numbers([text])] == values


def test_numbers_come_from_every_turn():
    assert [max(n.values) for n in spoken_numbers(["auto 90", "nahi 100"])] == [90, 100]


@pytest.mark.parametrize("unit,factor", [
    *((unit, 1000) for unit in "हज़ार হাজার ஆயிரம் వేలు ಸಾವಿರ ആയിരം ହଜାର".split()),
    *((unit, 100_000) for unit in "લાખ லட்சம் లక్ష".split())])
def test_units_in_every_script(unit, factor):
    assert spoken_numbers([f"3 {unit}"])[0].values == {3 * factor}


@pytest.mark.parametrize("text,marked", [
    ("₹50 ka", [True]), ("Rs. 50", [True]), ("rs 50", [True]), ("50 rupaye", [True]), ("50 रुपये", [True]),
    ("50 ரூபாய்க்கு", [True]), ("50 টাকা", [True]), ("50/-", [True]), ("2 hazaar 500 rupaye", [True]),
    ("chai 40 ₹50", [False, True]), ("40 rupaye 2 samosa", [True, False]), ("12 anda", [False]),
    ("5 रुमाल", [False]), ("hours 5", [False])])
def test_a_number_marked_as_rupees(text, marked):
    assert [n.marked for n in spoken_numbers([text])] == marked


THREE = "chai 40, samosa 35, auto 120"


@pytest.mark.parametrize("text,wrong", [
    (THREE, adds(("chai", 195))), ("samosa 30 ka, auto bhi liya", adds(("samosa", 30), ("auto", 120))),
    ("sabzi 130", adds(("sabzi", 1300))), ("toffee 8", adds(("toffee", 80))),
    ("toffee 5 aur pen 7", adds(("saman", 12))), ("chai 40 nahi 45 thi", done(dict(type="change", entry_id=1, amount=450, said_item="chai"))),
    ("2 kilo pyaz dedhu sou ka", adds(("pyaz", 150)))])
def test_an_amount_not_among_the_numbers_said_is_asked_about(text, wrong):
    assert said(text, wrong, wrong, ask(WHAT))[1].question == WHAT
    with pytest.raises(NotUnderstood):
        said(text, wrong, wrong, wrong)


@pytest.mark.parametrize("text,wrong,right", [
    (THREE, adds(("chai", 195)), adds(("chai", 40), ("samosa", 35), ("auto", 120))),
    ("chai 40 aur auto 70", adds(("chai", 40)), adds(("chai", 40), ("auto", 70)))])
def test_merged_or_dropped_amounts_are_looked_at_again(text, wrong, right):
    sarvam, result = said(text, wrong, right)
    assert len(result.actions) == len(json.loads(right)["actions"])
    check = sarvam.asked[1][-1]["content"]
    assert "40" in check and "took back" in check


@pytest.mark.parametrize("text,amount,calls", [
    ("sabzi 120", 120, 1), ("सब्ज़ी १२०", 120, 1), ("2 lakh fees", 200000, 1), ("2.25 लाख fees", 225000, 1),
    ("saadhe 3 hazaar", 3500, 1), ("sava 2 lakh", 225000, 1), ("paune 3 hazaar rupaye", 2750, 1),
    ("2 hazaar paanch sau", 2500, 1), ("2 hazaar 500 ka saman", 2500, 1), ("సాడే 3 వేలు", 3500, 2),
    ("12 anda 84 ka", 84, 2), ("2 kilo pyaz ₹50", 50, 2)])
def test_amounts_that_were_said(text, amount, calls):
    sarvam, result = said(text, *[adds(("saman", amount))] * calls)
    assert saved(result) == [("saman", amount)]


def test_numbers_before_a_unit_are_not_quoted_back():
    sarvam, _ = said("saadhe 3 hazaar kiraya, 70 auto", adds(("kiraya", 9000)), ask(WHAT))
    check = sarvam.asked[1][-1]["content"]
    assert "70" in check and "3000" not in check


@pytest.mark.parametrize("text,reply", [
    ("ek kilo cheeni pachaz", adds(("cheeni", 50))), ("shaam ki toffee pachaz", adds(("toffee", 50)))])
def test_an_amount_in_words_is_accepted_after_a_second_look(text, reply):
    assert said(text, reply, reply)[1].actions[0].amount_paise == 5000


def test_an_amount_in_words_equal_to_an_old_one_is_asked_about():
    copied = adds(("sabzi", 120))
    assert said("sabzi li", copied, ask(WHAT))[1].question == WHAT
    assert said("sabzi li", copied, copied, ask(WHAT))[1].question == WHAT


def test_digits_in_our_own_question_still_get_a_second_look():
    talk = [{"role": "assistant", "content": "120 wala?"}]
    copied = adds(("sabzi", 120))
    assert saved(said("haan", copied, {"correction": 0}, copied, talk=talk)[1]) == [("sabzi", 120)]


def test_digits_from_earlier_turns_count():
    talk = [{"role": "user", "content": "sabzi 120"}, {"role": "assistant", "content": "Aaj?"}]
    assert saved(said("haan", adds(("sabzi", 120)), {"correction": 0}, talk=talk)[1]) == [("sabzi", 120)]


def test_only_an_unused_price_marked_as_rupees_forces_a_question():
    chai = adds(("chai", 40))
    assert saved(said("chai 40, auto 70", chai, chai)[1]) == [("chai", 40)]
    assert said("chai 40, auto 70 rupaye", chai, chai, ask(WHAT))[1].question == WHAT


@pytest.mark.parametrize("second", [
    adds(("bus", 25), ("bus", 35)), adds(("bus ticket", 25), ("bus", 35)), adds(("bus", 25))])
def test_a_second_look_may_not_save_a_price_taken_back(second):
    assert said("bus 25, phir socha, 35 rupaye", adds(("bus", 35)), second, ask(WHAT))[1].question == WHAT


def test_a_second_look_may_not_add_an_expense_for_the_entry_being_changed():
    change = dict(type="change", entry_id=1, amount=50, said_item="chai")
    both = done(change, dict(type="add", item="chai", amount=45))
    assert said("chai 40 nahi 45, nahi 50 thi", done(change), both, ask(WHAT))[1].question == WHAT


def test_a_price_taken_back_can_be_confirmed():
    bus = adds(("bus", 35))
    assert saved(said("bus 25, phir socha, 35 rupaye", bus, bus)[1]) == [("bus", 35)]


@pytest.mark.parametrize("text,day", [
    ("petrol 500", "2025-12-24"), ("petrol 500", "2026-11-23")])
def test_an_old_date_nobody_said_is_looked_at_again(text, day):
    old, new = adds(("petrol", 500), date=day), adds(("petrol", 500), date="2026-12-24")
    sarvam, result = said(text, old, new)
    assert result.actions[0].day == date(2026, 12, 24)
    assert day in sarvam.asked[1][-1]["content"]


@pytest.mark.parametrize("text,day,doubted", [
    ("petrol 500", "2026-11-24", False), ("10 november petrol 500", "2026-11-10", False),
    ("24 december 2025 petrol 500", "2025-12-24", False), ("24 december petrol 500", "2025-12-24", True),
    ("petrol 500", "2026-11-23", True)])
def test_an_old_date_is_doubted_unless_it_was_said(text, day, doubted):
    reply = adds(("petrol", 500), date=day)
    sarvam = FakeSarvam(replies=[reply] * 2)
    result = interpret(sarvam, text, "hi-IN", ENTRIES, [], {}, [], TODAY)
    assert result.actions[0].day == date.fromisoformat(day)
    assert ("long ago" in sarvam.asked[-1][-1]["content"]) is doubted


@pytest.mark.parametrize("second", [
    adds(("petrol", 500), date="2025-12-25"), adds(("petrol", 500), date="2026-12-24"),
    adds(("petrol", 500), ("ghee", 2), date="2025-12-25")])
def test_a_second_look_not_about_dates_may_not_change_one(second):
    assert said("2 litre petrol 500", adds(("petrol", 500)), second, ask(WHAT))[1].question == WHAT


def test_a_second_look_may_not_change_the_date_of_a_correction():
    first, second = (done(dict(type="change", entry_id=1, amount=50, date=day, said_item="chai")) for day in (None, "2025-12-25"))
    assert said("2 chai 40 nahi 50 thi", first, second, ask(WHAT))[1].question == WHAT


@pytest.mark.parametrize("text", ["doodh aur dahi dedhu sou ke", "2 doodh aur dahi, 150"])
def test_a_second_look_may_not_count_one_price_twice(text):
    first, second = adds(("doodh aur dahi", 150)), adds(("doodh", 150), ("dahi", 150))
    sarvam, result = said(text, first, second, ask(WHAT))
    assert result.question == WHAT
    assert "One price for several things" in sarvam.asked[1][-1]["content"]


def test_more_expenses_than_numbers_said_get_a_second_look():
    twice, once = adds(("doodh", 150), ("dahi", 150)), adds(("doodh aur dahi", 150))
    assert saved(said("doodh aur dahi 150", twice, once)[1]) == [("doodh aur dahi", 150)]
    assert len(said("chai aur samosa 20-20", adds(("chai", 20), ("samosa", 20)))[1].actions) == 2


def test_a_fraction_may_not_lose_its_half_in_a_second_look():
    half, plain = adds(("kiraya", 3500)), adds(("kiraya", 3000))
    assert said("aadha upar 3 hazaar kiraya", half, plain, ask(WHAT))[1].question == WHAT


def test_a_unit_number_excuses_only_one_amount():
    both = adds(("kiraya", 2000), ("sabzi", 120))
    assert said("2 hazaar kiraya, sabzi bhi li", both, both, ask(WHAT))[1].question == WHAT
    wrong = adds(("kiraya", 190000))
    sarvam, _ = said("1 lakh kiraya", wrong, ask(WHAT))
    assert "100000" not in sarvam.asked[1][-1]["content"]


@pytest.mark.parametrize("text,answer,reply", [
    ("paid fourtie rupees for tea", "fourtie rupees", adds(("tea", 40))),
    ("pen ₹20, socha ₹30 ka tha", "₹30 wala", adds(("pen", 30)))])
def test_a_refused_price_is_asked_about_only_once(text, answer, reply):
    asked = said(text, reply, reply, ask(WHAT))[1]
    assert (asked.question, asked.actions) == (WHAT, [])
    talk = [{"role": "user", "content": text}, {"role": "assistant", "content": asked.question}]
    answered = said(answer, reply, {"correction": 0}, reply, talk=talk)[1]
    assert answered.question is None and len(answered.actions) == 1


@pytest.mark.parametrize("text,wrong", [
    ("3 hazaar kiraya", 30000), ("3 hazaar kiraya", 300), ("2.25 lakh kiraya", 22500), ("2 hazaar kiraya", 120),
    ("2 hazaar 500 kiraya", 900)])
def test_an_amount_far_from_the_one_said_is_asked_about_even_when_repeated(text, wrong):
    reply = adds(("kiraya", wrong))
    assert said(text, reply, reply, ask(WHAT))[1].question == WHAT


@pytest.mark.parametrize("text,amounts", [
    ("paune 1 lakh", [75000]), ("1 hazaar nau sau", [1900]), ("saadhe 3 hazaar kiraya, sava 1 lakh gaadi", [3500, 125000])])
def test_a_fraction_in_words_is_saved_at_once(text, amounts):
    reply = adds(*((f"cheez{n}", amount) for n, amount in enumerate(amounts)))
    assert [amount for _, amount in saved(said(text, reply)[1])] == amounts


def test_a_price_in_the_latest_answer_is_never_lost():
    talk = [{"role": "user", "content": "pen ₹20, nahi"}, {"role": "assistant", "content": WHAT}]
    pen = adds(("pen", 30))
    assert said("₹30, aur auto ₹70", pen, pen, ask(WHAT), talk=talk)[1].question == WHAT
    assert saved(said("₹30 wala", pen, pen, talk=talk)[1]) == [("pen", 30)]


def test_a_correction_to_the_amount_already_there_is_asked_about():
    """Seen live: "kappayude arupathu maatti ambathanju aakku" (not 60, make it 55) was saved as 60 again."""
    first = done(dict(type="change", said_item="chai", entry_id=1, amount=65))
    again = done(dict(type="change", said_item="chai", entry_id=1, amount=40))
    _, result = said("chai ka chalees hata ke pachpan kar do", first, again, json.dumps({"question": "Kitna karna hai?"}))
    assert result.question == "Kitna karna hai?" and not result.actions


@pytest.mark.parametrize("text,amounts", [
    ("make my latest one two nine zero", {129000, 29000}), ("tea one five zero", {15000}), ("one coffee two hundred", {20000}),
    ("two three", set()), ("one two", set())])
def test_a_price_said_digit_by_digit(text, amounts):
    """Sarvam writes English numbers as words, also those said one digit after the other."""
    assert said_in_words([text]) == amounts


@pytest.mark.parametrize("text", ["gym pe pichle mahine kitna gaya", "જિમ પાછળ ગયા મહિને કેટલા ઢીલા કર્યા મેં."])
def test_a_spoken_question_without_its_mark_is_still_a_question(text):
    """Speech comes without a question mark, and the check then took it for a new expense."""
    sarvam, result = said(text, done(lookup=dict(start="2026-11-01", end="2026-11-30", category="health", item=None)))
    assert result.lookup and not sarvam.decided
