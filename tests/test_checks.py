import pytest

from app.checks import spoken_numbers


@pytest.mark.parametrize("text,values", [
    ("chai 40, samosa 35", [40, 35]), ("₹1,500 ka saman", [1500]), ("1,00,000 diye", [100000]),
    ("chai 10,auto 20", [10, 20]), ("12.50 ka paan", [12.5]), ("सब्ज़ी १२० की", [120]),
    ("২৫০ টাকা", [250]), ("2 lakh fees", [200000]), ("1.5 लाख", [150000]), ("10 हज़ार", [10000]),
    ("5k ka phone", [5000]), ("2 kg aloo", [2]), ("2 hazaar 500", [2500]), ("dedh sau", [])])
def test_spoken_numbers(text, values):
    assert [max(n.values) for n in spoken_numbers([text])] == values


def test_numbers_come_from_every_turn():
    assert [max(n.values) for n in spoken_numbers(["auto 90", "nahi 100"])] == [90, 100]


@pytest.mark.parametrize("unit", "शे सौ শত સો ਸੌ நூறு వందల ನೂರು നൂറ് ଶହ हज़ार হাজার ஆயிரம் వేలు ಸಾವಿರ ആയിരം ହଜାର லட்சம் లక్ష".split())
def test_every_unit_allows_the_fraction_before_it(unit):
    number = spoken_numbers([f"3 {unit}"])[0]
    assert number.matches(350_000 if max(number.values) == 3000 else max(number.values) * 100 * 7 / 6)


@pytest.mark.parametrize("text", ["2 सौंफ", "2 સોનું", "2 শাড়ি", "2 saunf"])
def test_words_that_only_start_like_a_unit(text):
    assert max(spoken_numbers([text])[0].values) == 2
