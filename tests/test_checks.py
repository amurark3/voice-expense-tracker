import pytest

from app.checks import spoken_numbers


@pytest.mark.parametrize("text,values", [
    ("chai 40, samosa 35", [40, 35]), ("₹1,500 ka saman", [1500]), ("1,00,000 diye", [100000]),
    ("chai 10,auto 20", [10, 20]), ("12.50 ka paan", [12.5]), ("सब्ज़ी १२० की", [120]),
    ("২৫০ টাকা", [250]), ("2 lakh fees", [200000]), ("1.5 लाख", [150000]), ("10 हज़ार", [10000]),
    ("5k ka phone", [5000]), ("2 kg aloo", [2]), ("2 hazaar 500", [2500]), ("dedh sau", [])])
def test_spoken_numbers(text, values):
    assert [max(readings) for readings in spoken_numbers([text])] == values


def test_numbers_come_from_every_turn():
    assert [max(r) for r in spoken_numbers(["auto 90", "nahi 100"])] == [90, 100]
