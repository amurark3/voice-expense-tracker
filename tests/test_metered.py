"""Every request to Sarvam counts towards the day's ceiling."""
import pytest

from app.metered import CallsUsedUp, Metered
from tests.fakes import CHAI, FakeSarvam, done


class Uses:
    def __init__(self):
        self.used = 0

    def use(self, kind, key, day, limit):
        self.used += 1
        return self.used <= limit


def test_each_kind_of_request_counts_once():
    sarvam, uses = FakeSarvam(replies=[done(CHAI), {"a": 0.9}]), Uses()
    metered = Metered(sarvam, uses, 4)
    metered.ask([], None, 3, "gemma4")
    assert metered.decide("chai", {"a": "Tea?"}) == {"a": 0.9}
    metered.listen(b"x", "audio/mp4", "hi-IN")
    metered.speak("hi", "hi-IN")
    assert uses.used == 4 and sarvam.models == ["gemma4"] and sarvam.timeouts == [3]
    with pytest.raises(CallsUsedUp):
        metered.decide("chai", {"a": "Tea?"})
    assert len(sarvam.decided) == 1
