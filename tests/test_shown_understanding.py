"""What the page shows is understood like the words that were said, and never replaces them."""
from datetime import datetime, timedelta

import pytest

from app.answers import answer
from app.interpret import Lookup, interpret
from app.items import names_for
from app.recording import handle
from app.rules import INDIA
from app.store import Entry, Store
from tests.fakes import FakeSarvam, ask, done, looking, not_found, same

NOW = datetime(2026, 12, 25, 20, 0, tzinfo=INDIA)
TODAY = NOW.date()
YESTERDAY = TODAY - timedelta(1)
WHICH = "Which one?"


def entry(number, item, rupees, day=TODAY, category="groceries"):
    return Entry(number, 1, item, rupees * 100, category, day, False, 1)


SABZI, RASHAN = entry(1, "sabzi", 80), entry(2, "rashan", 300)
SHOWN = {"sabzi": "Vegetables", "rashan": "Groceries", "Daaru": "Alcohol"}


def said(text, *replies, entries=(SABZI, RASHAN), customs=("Daaru",), shown=None):
    sarvam = FakeSarvam(replies=list(replies))
    result = interpret(sarvam, text, "en-IN", list(entries), list(customs), {}, [], TODAY, shown=SHOWN if shown is None else shown)
    assert sarvam.replies == []
    return sarvam, result


def change(entry_id, name, **fields):
    return done(dict(type="change", entry_id=entry_id, said_item=name, **fields))


def delete(name, entry_id=1):
    return done(dict(type="delete", entry_id=entry_id, said_item=name))


def spent(**more):
    return done(lookup=looking("2026-12-25", "2026-12-25", **more))


def test_the_model_sees_both_names_where_they_differ():
    told = said("chai 40", done(dict(type="add", item="chai", amount=40)), shown={**SHOWN, "rashan": "rashan"})[0].asked[0][0]["content"]
    assert '"item": "sabzi", "shown_as": "Vegetables"' in told and '{"name": "Daaru", "shown_as": "Alcohol"}' in told
    assert '"shown_as": "rashan"' not in told and "never a request to rename" in told


@pytest.mark.parametrize("text,name", [
    ("vegetables was 90, not 80", "vegetables"), ("sabzi was 90, not 80", "sabzi"), ("vegetables was 90, not 80", "sabzi"),
    ("vegetables was 90, not 80", None)])
def test_either_name_is_the_entrys(text, name):
    sarvam, result = said(text, change(1, name, amount=90), same(1.0))
    [action] = result.actions
    assert (action.entry_id, action.amount_paise, action.item) == (1, 9000, None)
    assert "same_1" not in sarvam.decided[0][1] and f'"{text.split()[0]}"' in sarvam.decided[0][1]["other_1"].lower()


def test_the_shown_name_alone_needs_no_check():
    for text, reply in (("vegetables", delete("vegetables")), ("vegetables 80 not 90", change(1, "vegetables", amount=90))):
        sarvam, result = said(text, reply)
        assert result.actions and sarvam.decided == []


def test_the_shown_name_as_a_new_item_is_dropped():
    assert said("vegetables was 90, not 80", change(1, "vegetables", item="Vegetables", amount=90), same())[1].actions[0].item is None
    renamed = said("vegetables was fruit", change(1, "vegetables", item="fruit"), same())[1]
    assert renamed.actions[0].item == "fruit"


KIRANA = entry(3, "kirana", 300, YESTERDAY)
ALIKE = {**SHOWN, "kirana": "Groceries"}


def test_two_entries_shown_alike_are_asked_about():
    both = (RASHAN, KIRANA)
    sarvam, result = said("delete groceries", delete("groceries", 2), same(), ask(WHICH), entries=both, shown=ALIKE)
    order = sarvam.asked[1][-1]["content"]
    assert result.question == WHICH and '"kirana"' in order and '"rashan"' in order
    assert said("delete yesterday groceries", delete("groceries", 3), same(), entries=both, shown=ALIKE)[1].actions
    # The words that were said tell them apart.
    assert said("delete kirana", delete("kirana", 3), same(), entries=both, shown=ALIKE)[1].actions


def test_a_name_that_is_shown_for_another_entry_is_never_saved():
    reply = delete("vegetables", 2)
    assert said("delete vegetables", reply, same(1.0), reply, same(1.0), ask(WHICH))[1].question == WHICH


def test_a_shown_name_that_was_said_is_not_denied():
    assert said("delete vegetables", not_found(), same(), not_found(), ask(WHICH))[1].question == WHICH


@pytest.mark.parametrize("given,category,item", [
    ("Alcohol", "Daaru", None), ("daaru", "Daaru", None), ("milk dairy", "milk_dairy", None), ("milk_dairy", "milk_dairy", None),
    ("all", None, None), ("Everything", None, None), ("none", None, None), ("null", None, None),
    ("", None, None), (None, None, None)])
def test_the_category_asked_about(given, category, item):
    lookup = said("how much", spent(category=given), *([same(asks=1)] if category or item else []))[1].lookup
    assert (lookup.category, lookup.item) == (category, item)


def test_an_unknown_category_does_not_replace_the_item_asked_about():
    lookup = said("how much on beer", spent(category="drinks", item="beer"), same(asks=1))[1].lookup
    assert (lookup.category, lookup.item) == (None, "beer")


def test_an_own_category_called_like_everything_is_found():
    assert said("how much on all", spent(category="All"), same(asks=1), customs=["All"])[1].lookup.category == "All"


def test_a_question_that_names_a_shown_item_is_looked_at_again():
    sarvam, result = said("how much on vegetables", spent(), spent(item="vegetables"))
    assert result.lookup.item == "vegetables" and '"Vegetables"' in sarvam.asked[1][-1]["content"]


def test_an_expense_goes_to_the_category_that_the_page_shows():
    add = done(dict(type="add", item="wine", amount=200, category="Alcohol", user_named_category=True))
    assert said("wine 200 in alcohol", add)[1].actions[0].category == "Daaru"


def test_items_are_added_up_by_either_name_while_the_check_is_down():
    items = ["sabzi", "rashan", "Sabzi"]
    down = FakeSarvam(fail=True)
    assert names_for(down, "vegetables", items, SHOWN) == {"sabzi"} == names_for(down, "sabzi", items, SHOWN)
    assert names_for(down, "vegetables", items) == set()


@pytest.fixture
def mine(store: Store):
    list_id = store.create_visitor("en-IN")[1]
    for number, (item, rupees, category) in enumerate((("sabzi", 80, "vegetables_fruit"), ("rum", 300, "Daaru"), ("petrol", 2000, "fuel"))):
        add = done(dict(type="add", item=item, amount=rupees, category=category, user_named_category=category == "Daaru"))
        handle(store, FakeSarvam(replies=[add]), list_id, f"{item} {rupees}", "en-IN", f"s{number}", NOW)
    store.save_names(list_id, "en-IN", SHOWN, 0)
    return list_id


def test_known_names_reach_the_understanding_without_a_wait(store, mine):
    first = next(e for e in store.entries(mine, TODAY) if e.item == "sabzi")
    sarvam = FakeSarvam(replies=[change(first.id, "vegetables", item="Vegetables", amount=90), same()])
    assert handle(store, sarvam, mine, "vegetables was 90, not 80", "en-IN", "r1", NOW).kind == "saved"
    [now] = [e for e in store.entries(mine, TODAY) if e.id == first.id]
    assert (now.item, now.amount_paise, len(sarvam.asked)) == ("sabzi", 9000, 1)


def test_the_answer_is_about_the_category_or_item_that_the_page_shows(store, mine):
    sarvam = FakeSarvam(replies=[spent(category="Alcohol"), same(asks=1)])
    assert "300 rupees on Alcohol" in handle(store, sarvam, mine, "how much on alcohol", "en-IN", "r1", NOW).answer
    lookup = Lookup(TODAY, TODAY, None, "vegetables")
    assert "80 rupees on vegetables" in answer(FakeSarvam(fail=True), store, mine, lookup, "en-IN", TODAY)


# After the review

BREAD = entry(7, "bread", 40)


@pytest.mark.parametrize("text,name,latest", [
    ("delete the bread knife", "bread knife", BREAD), ("delete the bread knife", None, entry(8, "rent", 900)),
    ("vegetable knife hatao", "vegetable knife", entry(7, "sabzi", 80)), ("bread wala last hatao", "last", BREAD)])
def test_a_message_with_an_entrys_name_never_only_points(text, name, latest):
    reply, chances = delete(name, latest.id), same(0.05, other=0.95, named=0.02)
    entries = [BREAD, latest] if latest is not BREAD else [latest, RASHAN]
    assert said(text, reply, chances, reply, chances, ask(WHICH), entries=entries)[1].question == WHICH


def test_a_short_word_is_no_name_that_starts_with_it():
    reply = delete("the last one", 7)
    entries = [entry(7, "theatre", 500), RASHAN]
    assert said("delete the last one", reply, same(nameless=1), entries=entries)[1].actions


@pytest.mark.parametrize("name,item", [("grocery", "Grocery"), ("the groceries", "the groceries"), ("groceries", "Groceries")])
def test_what_they_call_an_entry_now_is_not_its_new_name(name, item):
    result = said(f"{name} was 330, not 300", change(2, name, item=item, amount=330), same(1.0))[1]
    assert (result.actions[0].item, result.actions[0].amount_paise) == (None, 33000)


def test_a_real_new_name_is_still_taken():
    result = said("book nahi, notebook thi", change(5, "book", item="notebook"), same(), entries=[entry(5, "book", 90)])[1]
    assert result.actions[0].item == "notebook"


@pytest.mark.parametrize("word", ["total", "overall", "expenses", "n/a"])
def test_a_category_that_does_not_exist_is_asked_about_again(word):
    sarvam, result = said("how much in total", spent(category=word), same(asks=1), spent())
    assert (result.lookup.category, result.lookup.item) == (None, None) and f'"{word}"' in sarvam.asked[1][-1]["content"]


@pytest.mark.parametrize("again", [spent(category="cigars"), spent(item="cigars")])
def test_a_thing_given_as_a_category_is_looked_up_as_an_item(again):
    result = said("how much on cigars", spent(category="cigars"), same(asks=1), again)[1]
    assert (result.lookup.category, result.lookup.item) == (None, "cigars")


@pytest.mark.parametrize("other,denied", [(0.52, False), (0.69, False), (0.7, True)])
def test_a_denial_needs_a_clearer_answer_than_a_question(other, denied):
    rest = [] if denied else [not_found(), ask(WHICH)]
    assert said("sabzi jo dukaan se li hatao", not_found(), same(other=other), *rest)[1].not_found is denied


def test_entries_shown_alike_are_asked_about_in_another_script_too():
    both = (RASHAN, entry(3, "Groceries", 90, YESTERDAY))
    for picked in (2, 3):
        assert said("ग्रॉसरी हटा दो", delete("ग्रॉसरी", picked), same(1.0), ask("कौन सा?"), entries=both)[1].question == "कौन सा?"
    assert said("कल की ग्रॉसरी हटा दो", delete("ग्रॉसरी", 3), same(1.0), entries=both)[1].actions


@pytest.mark.parametrize("text,name", [("vegetable was 90, not 80", "vegetable"), ("veggies was 90, not 80", "veggies")])
def test_the_check_is_asked_with_the_name_on_the_page(text, name):
    sarvam, result = said(text, change(1, name, amount=90), same(1.0))
    assert result.actions and 'something other than "Vegetables" itself' in sarvam.decided[0][1]["other_1"]
