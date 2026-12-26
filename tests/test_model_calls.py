"""How many calls a sentence may cost, and for how long."""
import pytest

from app.interpret import NotUnderstood
from app.metered import CallsUsedUp
from app.sarvam import SarvamUnavailable
from tests.fakes import CHAI, FakeSarvam, ask, done, same
from tests.test_interpret import DELETE, run


def test_all_calls_share_one_deadline(monkeypatch):
    clock = iter([100.0, 101.0, 117.5, 121.0])
    monkeypatch.setattr("app.interpret.time.monotonic", lambda: next(clock))
    bad = done(dict(type="delete", entry_id=99))
    sarvam = FakeSarvam(replies=["{oops", bad, done(CHAI)])
    with pytest.raises(NotUnderstood):
        run(sarvam)
    assert sarvam.timeouts == [3, 2.5]


def test_expired_deadline_is_unavailable(monkeypatch):
    clock = iter([100.0, 101.0, 120.5, 120.5])
    monkeypatch.setattr("app.interpret.time.monotonic", lambda: next(clock))
    sarvam = FakeSarvam(replies=["{oops", done(CHAI)])
    with pytest.raises(SarvamUnavailable):
        run(sarvam)
    assert len(sarvam.asked) == 1


BUSY = SarvamUnavailable("ask: busy", retryable=True)


def ticking(monkeypatch, *times):
    clock = iter(times)
    monkeypatch.setattr("app.interpret.time.monotonic", lambda: next(clock))


def test_the_backup_model_answers_when_the_main_one_does_not(monkeypatch):
    ticking(monkeypatch, 0, 1, 4, 4)
    sarvam = FakeSarvam(replies=[BUSY, done(CHAI)])
    assert run(sarvam).actions
    assert (sarvam.models, sarvam.timeouts) == (["gemma4", "sarvam-105b"], [3, 6])
    assert sarvam.asked[0] == sarvam.asked[1]


def test_the_backup_model_answers_when_the_main_one_is_refused():
    sarvam = FakeSarvam(replies=[SarvamUnavailable("ask: NotFoundError"), done(CHAI)])
    assert run(sarvam).actions and sarvam.models == ["gemma4", "sarvam-105b"]


def test_a_main_model_that_failed_is_left_alone_for_the_rest_of_the_sentence():
    sarvam = FakeSarvam(replies=[BUSY, "{oops", done(CHAI), {"correction": 0}])
    assert run(sarvam).actions
    assert sarvam.models == ["gemma4", "sarvam-105b", "sarvam-105b"] and sarvam.timeouts == [3, 6, 6]


def test_an_unusable_reply_goes_back_to_the_main_model():
    sarvam = FakeSarvam(replies=["{oops", done(CHAI), {"correction": 0}])
    assert run(sarvam).actions and sarvam.models == ["gemma4", "gemma4"]


def test_the_backup_model_is_checked_as_strictly():
    wrong = done({**CHAI, "amount": 400})
    sarvam = FakeSarvam(replies=[BUSY, wrong, wrong, ask("Kitna?")])
    assert run(sarvam).question == "Kitna?"


def test_the_check_is_skipped_when_it_could_pass_the_deadline(monkeypatch):
    ticking(monkeypatch, 0, 1, 16.5, 17)
    sarvam = FakeSarvam(replies=[DELETE, ask("Kaunsa?")])
    assert run(sarvam, text="juice hata do").question == "Kaunsa?" and sarvam.decided == []


def test_a_second_busy_reply_is_final(monkeypatch):
    ticking(monkeypatch, 0, 1, 2, 3)
    sarvam = FakeSarvam(replies=[BUSY, BUSY])
    with pytest.raises(SarvamUnavailable):
        run(sarvam)
    assert len(sarvam.asked) == 2


@pytest.mark.parametrize("error,now", [(BUSY, 15.5), (CallsUsedUp("calls"), 2)])
def test_no_backup_when_late_or_when_the_day_is_used_up(monkeypatch, error, now):
    ticking(monkeypatch, 0, 1, now)
    sarvam = FakeSarvam(replies=[error])
    with pytest.raises(SarvamUnavailable):
        run(sarvam)
    assert len(sarvam.asked) == 1


def test_the_check_of_an_entry_leaves_all_three_chat_calls():
    wrong = done(dict(type="change", entry_id=7, amount=1500, said_item="auto"))
    sarvam = FakeSarvam(replies=[wrong, same(True), wrong, ask("Kitna?")])
    assert run(sarvam, text="auto wala 120 nahi 150 tha").question == "Kitna?"
    assert (len(sarvam.asked), len(sarvam.decided)) == (3, 1)


def test_a_name_never_costs_more_than_three_chat_calls_and_one_check():
    sarvam = FakeSarvam(replies=["{oops", DELETE, same(0.5), ask(""), ask("Kaunsa?")])
    with pytest.raises(NotUnderstood):
        run(sarvam, text="juice hata do")
    assert (len(sarvam.asked), len(sarvam.decided)) == (3, 1)


def test_a_refused_busy_request_does_not_use_up_a_call(monkeypatch):
    ticking(monkeypatch, *range(20))
    sarvam = FakeSarvam(replies=[DELETE, same(0.5), BUSY, ask("Kaunsa?")])
    assert run(sarvam, text="juice hata do").question == "Kaunsa?"
