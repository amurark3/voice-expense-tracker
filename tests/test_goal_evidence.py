"""A price or day needs its own occurrence on the right side of a mixed request."""
from datetime import date, timedelta

import pytest

from app.interpret import interpret
from app.speech import Speech
from tests.fakes import CHAI, FakeSarvam, ask, wish
from tests.test_goal_meets_expenses import DOWN, TEA, checks
from tests.test_names import TODAY, WHICH, add, cost, entry


def read(text, reply, *answers, entries=(TEA,)):
    fake = FakeSarvam(replies=[reply, *answers])
    return interpret(fake, text, "en-IN", list(entries), [], {}, [], TODAY)


@pytest.mark.parametrize("text", [
    "I have 9000 and want to save 2000", "I have 9000 and want to save two thousand",
    "मेरे पास ९००० हैं और दो हज़ार बचाने हैं", "আমার কাছে ৯০০০ আছে ২০০০ জমাতে চাই"])
@pytest.mark.parametrize("check", [checks(), DOWN])
def test_saving_is_not_payment(text, check):
    reply = wish("set", dict(type="add", amount=2000, item="gold"), money=9000)
    result = read(text, reply, check, reply, ask("Did you pay for gold?"))
    assert not result.actions and result.question


@pytest.mark.parametrize("text", [
    "kal wali tea hata do 2000 bachane hain", "yesterday's tea delete it save 2000",
    "कल वाली चाय हटा दो २००० बचाने हैं", "delete yesterday's tea and save 2000"])
def test_entry_day_survives_a_goal(text):
    name = "चाय" if "चाय" in text else "tea"
    reply = wish("set", dict(type="delete", entry_id=9, said_item=name), saving=2000)
    result = read(text, reply, checks(), ask(WHICH), entries=[entry(name, 9)])
    assert not result.actions and result.question


@pytest.mark.parametrize("price", [None, 600])
@pytest.mark.parametrize("text", [
    "delete tea can I buy boots today for 600", "delete tea, can I buy boots today for 600",
    "delete tea and can I buy boots today for 600"])
def test_goal_day_never_selects_tea(text, price):
    reply = wish("afford", dict(type="delete", entry_id=9, said_item="tea"), item="boots", price=price)
    teas = [TEA, entry("tea", 8, 40, TODAY - timedelta(1))]
    result = read(text, reply, checks(), ask(WHICH), entries=teas)
    assert not result.actions and result.question


@pytest.mark.parametrize("saving", [None, 1500])
def test_goal_is_not_the_old_price(saving):
    reply = wish("set", dict(type="change", entry_id=3, said_item="shoes", amount=900), saving=saving)
    result = read("I bought shoes for 900 and want to save 1500", reply, checks(correction=0.01),
                  ask(WHICH), entries=[entry("shoes", 3, 1500)])
    assert result.question and not result.actions


@pytest.mark.parametrize("text", [
    "Chai 40, can I buy a pen for 40", "chai 40 can I buy a pen for 40", "can I buy a pen for 40 and chai 40",
    "chai 40 और ४० की कलम ले लूँ", "chai ৪০ আর ৪০ টাকায় কলম কিনতে পারি"])
def test_equal_prices_are_separate(text):
    reply = wish("afford", CHAI, dict(type="add", item="pen", amount=40), price=40, item="pen")
    result = read(text, reply, checks())
    assert [a.item for a in result.actions] == ["chai"] and result.goal.price == 4000


@pytest.mark.parametrize("text,reply", [
    ("chai 40 and can I buy a pen", wish("afford", CHAI, price=40, item="pen")),
    ("chai 40 and I want to save", wish("set", CHAI, saving=40))])
def test_entry_cannot_fill_a_goal(text, reply):
    result = read(text, reply, checks())
    assert [a.item for a in result.actions] == ["chai"]
    assert result.goal.price is result.goal.saving is None


def test_goal_cannot_supply_a_new_price():
    reply = wish("set", dict(type="change", entry_id=9, amount=2000, said_item="tea"), saving=2000)
    result = read("correct tea and save 2000", reply, checks(correction=1), ask(WHICH))
    assert not result.actions and result.question


def test_unpriced_question_has_its_own_day():
    reply = wish("afford", dict(type="delete", entry_id=9, said_item="tea"), item="boots")
    teas = [TEA, entry("tea", 8, 40, TODAY - timedelta(1))]
    result = read("delete tea, can I buy boots today", reply, checks(), ask(WHICH), entries=teas)
    assert not result.actions and result.question


@pytest.mark.parametrize("text", [
    "save 2000 delete yesterday's tea", "kal wali tea hata do do hazaar bachane hain",
    "कल वाली चाय हटा दो दो हज़ार बचाने हैं"])
def test_a_day_cannot_disappear_with_the_wish(text):
    name = "चाय" if "चाय" in text else "tea"
    reply = wish("set", dict(type="delete", entry_id=9, said_item=name), saving=2000)
    result = read(text, reply, checks(), ask(WHICH), entries=[entry(name, 9)])
    assert result.question and not result.actions


def test_goal_only_day_cannot_move_an_expense():
    reply = wish("afford", dict(type="change", entry_id=9, said_item="tea", date=str(TODAY - timedelta(1))))
    result = read("correct tea can I buy yesterday's paper", reply, checks(), ask(WHICH))
    assert result.question and not result.actions


def test_repeated_wish_cannot_become_paid_by_filling_the_goal():
    reply = wish("afford", dict(type="add", item="bag", amount=500), price=1000)
    result = read("can I buy a bag for 500 or 1000", add("bag", 500), checks(), reply, ask(WHICH))
    assert not result.actions and result.question


def test_the_price_check_in_words_sees_only_the_expense():
    reply = wish("set", dict(type="add", item="tea", amount=250), saving=2000)
    fake = FakeSarvam(replies=[reply, checks()])
    interpret(fake, "tea dhaayi sou aur do hazaar bachane hain", "en-IN", [], [], {}, [], TODAY)
    price = next(q["amount_1"] for _, q in fake.decided if "amount_1" in q)
    assert "dhaayi sou" in price and "do hazaar" not in price
    saving = next(q["said_saving"] for _, q in fake.decided if "said_saving" in q)
    assert "save" in saving


def test_an_expense_is_not_the_goal_even_when_the_model_omits_the_goal():
    result = read("shoes 900 and I want to save 1500", cost("shoes", 900, 3), checks(correction=0),
                  ask(WHICH), entries=[entry("shoes", 3, 1500)])
    assert result.question and not result.actions


@pytest.mark.parametrize("text", [
    "delete tea and today can I buy a coat", "delete tea, today can I buy a coat",
    "tea hata do aur aaj 500 ke joote le loon", "tea hata do aaj 500 ke joote le loon"])
def test_day_before_the_goal_is_not_a_selection(text):
    reply = wish("afford", dict(type="delete", entry_id=9, said_item="tea"), item="coat")
    teas = [TEA, entry("tea", 8, 40, TODAY - timedelta(1))]
    result = read(text, reply, checks(), ask(WHICH), entries=teas)
    assert not result.actions and result.question


def test_an_alternative_is_not_a_payment():
    reply = wish("afford", CHAI, item="coffee", price=60)
    result = read("can I buy coffee for 60 or chai for 40", reply, checks(), reply, ask("Did you buy chai?"))
    assert not result.actions and result.question


def test_explicit_money_does_not_pick_an_entry():
    reply = wish("set", dict(type="delete", entry_id=9, said_item="tea"), money=40)
    result = read("tea hata do mere paas 40 hain", reply, checks(), ask(WHICH), entries=[TEA, entry("tea", 8, 80)])
    assert not result.actions and result.question


def test_final_entry_day_is_not_lost_before_another_request():
    reply = wish("afford", dict(type="delete", entry_id=9, said_item="tea"), item="boots")
    result = read("delete tea yesterday can I buy boots", reply, checks(), ask(WHICH))
    assert not result.actions and result.question


def test_an_unrecognized_goal_phrase_does_not_release_its_amount():
    reply = wish("set", dict(type="delete", entry_id=9, said_item="tea"), saving=40)
    result = read("delete tea earmark 40 for later", reply, checks(), ask(WHICH), entries=[TEA, entry("tea", 8, 80)])
    assert not result.actions and result.question


@pytest.mark.parametrize("text", [
    "May I have a watch for 1500", "Could we possibly buy a watch for 1500",
    "Would it be fine to get a watch for 1500?", "१५०० की घड़ी ठीक रहेगी?"])
def test_uncertain_question_in_an_outage(text):
    reply = add("watch", 1500)
    result = read(text, reply, DOWN, reply, ask("Did you pay for it?"))
    assert not result.actions and result.question


@pytest.mark.parametrize("price", [None, 40])
def test_omitting_the_entry_does_not_free_its_price(price):
    result = read("chai 40 and can I buy a fan", wish("afford", price=price, item="fan"), checks())
    assert result.goal.price is None


@pytest.mark.parametrize("text", ["saadhe 3 hazaar ke joote le loon", "साढ़े ३ हज़ार का कोट ले लूँ"])
def test_a_fraction_is_not_rounded_down_to_supply_a_price(text):
    result = read(text, wish("afford"), checks())
    assert result.goal.price in (None, 350_000)


def test_a_goal_date_does_not_backdate_a_purchase():
    reply = wish("set", {**CHAI, "date": str(TODAY - timedelta(1))}, saving=500)
    result = read("chai 40 and save 500 from yesterday", reply, ask("Which day was the chai?"))
    assert not result.actions and result.question


BEFORE = [{"role": "user", "content": "tea dhaayi sou"}, {"role": "assistant", "content": "Was it 250 rupees?"}]


def _confirmed(answer):
    return Speech(answer, BEFORE, [], date(2026, 12, 26), "en-IN", {}, frozenset({25_000}), proposal="x").confirmed


@pytest.mark.parametrize("answer", [
    "ji haan", "हाँ जी", "जी हाँ", "Yes, correct.", "yes it was", "yep", "ok", "sahi hai", "हो बरोबर", "ஆமா", "ஆமாம்", "അതെ അതെ",
    "হ্যাঁ ঠিক", "అవును అండి", "ಹೌದು ಹೌದು", "ହଁ ଠିକ୍", "ਹਾਂ ਜੀ", "હા બરાબર", "haan 250", "yes, 250 rupees"])
def test_a_yes_in_everyday_words(answer):
    assert _confirmed(answer) == {25_000}


@pytest.mark.parametrize("answer", [
    "rehne do", "haan rehne do", "yes for the boots", "haan aur chai 40", "haan 205", "250 for boots", "ji", "it was", "yes?",
    "ok leave it", "ठीक नहीं", "sahi nahi hai", "haan, can I buy boots"])
def test_not_a_yes_to_the_price(answer):
    assert not _confirmed(answer)
