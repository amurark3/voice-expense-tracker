"""Amounts said in words are read in every language, and what cannot be read is left to the check."""
from datetime import date

import pytest

from app.checks import otherwise_read, unsaid, unused
from app.number_words import number_words, read_all, said_in_words
from app.plain_words import only_points
from app.rules import Action
from app.speech import Speech


def rupees(text):
    return sorted(paise / 100 for paise in said_in_words([text]))


@pytest.mark.parametrize("text,amounts", [
    ("kele pachaas ke", [50]), ("paune paanch sau ka cake", [475]), ("sava sau", [125]), ("dhai hazaar", [2500]), ("dedh lakh", [150000]),
    ("एक सौ उनहत्तर रुपये", [169]), ("साढ़े सात सौ", [750]), ("तीन हज़ार दो सौ", [3200]),
    ("দুশো পঁচিশ টাকা", [225]), ("সাড়ে নয়শো", [950]), ("উনিশ", [19]), ("अडीचशे", [250]), ("साडेपाचशे", [550]), ("एकशे ऐंशी", [180]),
    ("ચારસો પાંત્રીસ", [435]), ("અઢીસો", [250]), ("ਤਿੰਨ ਸੌ ਪੈਂਤੀ", [335]), ("ਢਾਈ ਸੌ", [250]), ("ଦୁଇଶହ କୋଡ଼ିଏ", [220]), ("ଅଢ଼େଇଶହ", [250]),
    ("முந்நூத்தி நாப்பது", [340]), ("ஆயிரத்து இருநூறு", [1200]), ("எண்பத்தேழு", [87]), ("ఎనిమిది వందల యాభై", [850]), ("నూట పదిహేను", [115]),
    ("ಮುನ್ನೂರ ಹದಿನೈದು", [315]), ("ಎಂಟುನೂರು", [800]), ("ಇಪ್ಪತ್ತಾರು", [26]), ("ഇരുനൂറ്റി മുപ്പത്", [230]), ("തൊണ്ണൂറ്റിയഞ്ച്", [95]), ("ആയിരത്തി അഞ്ഞൂറ്", [1500]),
    ("one thirty for the bus", [130]), ("three hundred and forty five", [345]), ("nineteen hundred", [1900]), ("two thousand five hundred", [2500]),
    ("sadhe 6 sau", [650]), ("paune 4 hazaar", [3750]), ("munnooru rubai", [300]), ("iravai aidu", [25])])
def test_an_amount_in_words(text, amounts):
    assert rupees(text) == amounts


@pytest.mark.parametrize("text", ["", "chai hata do", "chai 40", "so do that", "the last one", "chhe din", "2 hazaar", "phone 5 ka", "dosa hatao"])
def test_no_amount_in_words(text):
    assert rupees(text) == []


def test_two_amounts_are_not_added_up():
    assert rupees("bread forty, milk sixty") == [40, 60]
    assert rupees("पाव चालीस और दूध साठ") == [40, 60]
    assert rupees("kela tees seb nabbe") == [30, 90]


def add(amount, item="cake"):
    return Action("add", None, item, amount * 100, "other", date(2026, 12, 25))


def speech(text):
    return Speech(text, [], [], date(2026, 12, 25), "hi-IN")


def test_an_amount_that_code_reads_needs_no_check_and_another_one_does():
    said = speech("cake paune paanch sau ka")
    assert unsaid([add(475)], said) == set() and unsaid([add(500)], said) == {50000}
    assert otherwise_read([add(500)], said) and not otherwise_read([add(475)], said)
    # "Tees" is not in what was read, so nobody but the check knows.
    assert not otherwise_read([add(500)], speech("cake paanchsaw ka"))


@pytest.mark.parametrize("text", ["cake ₹300, sorry, ₹350", "cake 300 rupaye, arre nahi, 350 rupaye", "कचौड़ी ₹300, नहीं ₹350 की", "cake 300, no wait, 350"])
def test_a_price_corrected_at_once_is_not_missing(text):
    assert unused([add(350)], speech(text)) == []
    assert unused([add(300)], speech(text)) != []


@pytest.mark.parametrize("text", ["cake 300, pen 350", "cake 300 nahi pen 350", "cake 300, 350"])
def test_a_price_of_another_thing_is_missing(text):
    assert unused([add(350)], speech(text)) != []


def test_a_digit_inside_an_amount_in_words_is_used():
    assert unused([add(650)], speech("cake sadhe 6 sau ka")) == []
    assert unused([add(6)], speech("cake sadhe 6 sau ka")) == [] and unused([add(3750)], speech("paune 4 hazaar")) == []


def test_number_words_name_nothing():
    assert only_points("pachaas wala hata do") and only_points("నూట యాభై తీసేయి")
    assert number_words("do cake hata do") == set()  # too small to be sure of
    assert all(read.words for read in read_all("dedh sau"))
