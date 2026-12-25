"""How many calls a sentence may cost, and for how long."""
import pytest

from app.interpret import NotUnderstood
from app.sarvam import SarvamUnavailable
from tests.fakes import CHAI, FakeSarvam, ask, done, same
from tests.test_interpret import DELETE, run


def test_all_calls_share_one_deadline(monkeypatch):
    clock = iter([100.0, 101.0, 112.0, 121.0])
    monkeypatch.setattr("app.interpret.time.monotonic", lambda: next(clock))
    bad = done(dict(type="delete", entry_id=99))
    sarvam = FakeSarvam(replies=["{oops", bad, done(CHAI)])
    with pytest.raises(NotUnderstood):
        run(sarvam)
    assert sarvam.timeouts == [19.0, 8.0]


def test_expired_deadline_is_unavailable(monkeypatch):
    clock = iter([100.0, 101.0, 120.5])
    monkeypatch.setattr("app.interpret.time.monotonic", lambda: next(clock))
    sarvam = FakeSarvam(replies=["{oops", done(CHAI)])
    with pytest.raises(SarvamUnavailable):
        run(sarvam)
    assert len(sarvam.asked) == 1


BUSY = SarvamUnavailable("ask: busy", retryable=True)


def ticking(monkeypatch, *times):
    clock, slept = iter(times), []
    monkeypatch.setattr("app.interpret.time.monotonic", lambda: next(clock))
    monkeypatch.setattr("app.interpret.time.sleep", slept.append)
    return slept


def test_a_busy_chat_call_is_retried_once(monkeypatch):
    slept = ticking(monkeypatch, 0, 1, 2, 3)
    sarvam = FakeSarvam(replies=[BUSY, done(CHAI)])
    assert run(sarvam).actions and slept == [1]
    assert sarvam.timeouts == [19, 17]


def test_a_second_busy_reply_is_final(monkeypatch):
    ticking(monkeypatch, 0, 1, 2, 3)
    sarvam = FakeSarvam(replies=[BUSY, BUSY])
    with pytest.raises(SarvamUnavailable):
        run(sarvam)
    assert len(sarvam.asked) == 2


@pytest.mark.parametrize("error,now", [(BUSY, 15.5), (SarvamUnavailable("down"), 2)])
def test_no_retry_when_late_or_not_busy(monkeypatch, error, now):
    ticking(monkeypatch, 0, 1, now)
    sarvam = FakeSarvam(replies=[error])
    with pytest.raises(SarvamUnavailable):
        run(sarvam)
    assert len(sarvam.asked) == 1


def test_a_sentence_never_costs_more_than_three_calls():
    sarvam = FakeSarvam(replies=["{oops", DELETE, same("juice", False), ask("Kaunsa?")])
    with pytest.raises(NotUnderstood):
        run(sarvam, text="juice hata do")
    assert len(sarvam.asked) == 3


def test_a_refused_busy_request_does_not_use_up_a_call(monkeypatch):
    ticking(monkeypatch, *range(20))
    sarvam = FakeSarvam(replies=[DELETE, BUSY, same("juice", False), BUSY, ask("Kaunsa?")])
    assert run(sarvam, text="juice hata do").question == "Kaunsa?"
