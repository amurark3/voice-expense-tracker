from datetime import timedelta

import pytest

from app.habit_nudges import _match
from app.habit_sums import analyse
from app.habit_tries import by_date, evaluate, plan_for
from app.habits import goal
from app.pot_sums import Pot
from tests.test_goal_check import build  # noqa: F401
from tests.test_habits import TODAY, cover, expense, report, seed
from tests.test_habit_tries import TRIES, later, read, start, week
from tests.test_pots import add, data


def test_frequent_coffee_is_never_monthly():
    f, = report(cover()+[expense(i, 6500, "coffee") for i in range(0, 90, 2)])["findings"]
    assert (f["kind"], f["count"]) == ("often", 14)


def test_one_stray_in_the_entire_window():
    rows = [expense(i, 30000, "Netflix") for i in (0, 30, 60)]
    rows.append(expense(10, 12000, "Netflix"))
    assert report(cover()+rows)["findings"][0]["kind"] == "same"
    rows.append(expense(42, 15000, "Netflix"))
    assert all(f["kind"] != "same" for f in report(cover()+rows)["findings"])


@pytest.mark.parametrize("names", [
    "maid cook driver watchman tutor", "बाई रसोइया ड्राइवर चौकीदार ट्यूटर", "ঝি রাঁধুনি চালক দারোয়ান গৃহশিক্ষক",
    "வேலைக்காரி சமையல்காரர் ஓட்டுநர் காவலர் ஆசிரியர்", "పనిమనిషి వంటమనిషి డ్రైవర్ కాపలాదారు ట్యూటర్",
    "मोलकरीण स्वयंपाकी चालक पहारेकरी शिकवणी", "કામવાળી રસોઈયા ડ્રાઇવર ચોકીદાર શિક્ષક",
    "ಕೆಲಸದವಳು ಅಡುಗೆಯವರು ಚಾಲಕ ಕಾವಲುಗಾರ ಶಿಕ್ಷಕ", "വേലക്കാരി പാചകക്കാരൻ ഡ്രൈവർ കാവൽക്കാരൻ അധ്യാപകൻ",
    "ਕੰਮਵਾਲੀ ਰਸੋਈਆ ਡਰਾਈਵਰ ਚੌਕੀਦਾਰ ਅਧਿਆਪਕ", "କାମବାଲି ରୋଷେୟା ଡ୍ରାଇଭର ଜଗୁଆଳି ଶିକ୍ଷକ"])
def test_monthly_wages_and_unknowns_are_not_savings(names):
    for name, category in [("Netflix", "house_help"), ("water", "other"), ("maid subscription", "other"),
                           *((n, "other") for n in names.split())]:
        assert not report(cover()+[expense(i, 300000, name, category) for i in (0, 30, 60)])["findings"]


def check_plan(rows, kind, week_rows):
    f = next(f for f in analyse(rows+cover(), TODAY)[2] if f.kind == kind)
    t = dict(plan_for(f), start=TODAY, answer=None)
    assert not _match(week_rows[0], [], [t], [], TODAY, False)
    assert evaluate(t, by_date(week_rows), TODAY+timedelta(7))[:2] == ("kept", 0)
    return t


def test_small_excludes_daily_chai_even_after_start():
    rows = [expense(i, 2000, "chai") for i in range(28)]
    rows += [expense(i+1, 6000, "Snack "+str(i//3)) for i in range(12)]
    t = check_plan(rows, "small", [expense(-i, 2000, "chai") for i in range(7)])
    assert (t["usual"], t["limit"], t["price"], t["cost"]) == (3, 2, 6000, 18000)


def test_day_does_not_count_one_off():
    rows = [expense(i, 30000, "Ola", "local_travel") for i in (7, 14, 21)]
    extra = expense(0, 50000, "picnic")
    check_plan(rows+[extra], "day", [extra]+[expense(-i) for i in range(1, 5)])


def test_fractional_week_survives_limit_change_and_move(build, monkeypatch):
    c = build(goal=False)
    seed(c, 5)
    add(c)
    t = data(start(c))
    path = TRIES+f'/{t["id"]}'
    data(c.patch(path, json={"limit": 1}))
    data(c.post("/api/entries", json=dict(item="Swiggy", category="eating_out", amount=150, request_id="buy")))
    week(c)
    later(monkeypatch, 7)
    page = read(c)
    assert page["try"]["saved"] == page["done"]["kept_amount"] == 37.56
    data(c.post(path+"/put", json={"request_id": "once"}))
    assert read(c)["done"]["put"] == 37.56


def test_sooner_uses_the_entire_remaining_time():
    pot = Pot(1, "Trip", "trip", 1500000, None, 300000, TODAY, 0, 1, 300000, 0, None, False)
    assert goal(pot, TODAY, 100000)["sooner"] == 30  # 120 days vs 90


@pytest.mark.parametrize("fields,shown", [
    (dict(target=5000000, due=TODAY+timedelta(100)), dict(percent=7, sooner=None)),
    (dict(target=10000, due=TODAY+timedelta(100)), dict(percent=None, sooner=None)),
    (dict(target=5000000, due=TODAY-timedelta(1), saved=10), dict(percent=None, sooner=None)),
    (dict(target=5000000, due=TODAY, saved=10), dict(percent=None, sooner=None)),
    (dict(target=5000000, monthly=10000), dict(percent=None, sooner=None)),
    (dict(target=1500000, monthly=300000, saved=300000, fixed=False), dict(percent=None, sooner=30)),
    (dict(target=5000000, saved=100, since=TODAY-timedelta(14), fixed=False), dict(percent=None, sooner=None))])
def test_no_figure_that_nobody_can_picture(fields, shown):
    usual = dict(id=1, name="Goa", icon="trip", target=0, due=None, monthly=None, started=TODAY-timedelta(20), pinned=0,
                 batch=1, saved=0, put=0, since=None, fixed=True)
    result = goal(Pot(**{**usual, **fields}), TODAY, 100000)
    assert {k: result[k] for k in shown} == shown


def test_no_praise_for_a_book_that_was_hardly_filled_in():
    old = [expense(i, 30000) for i in range(28, 56)]
    few = [expense(i, 3400, "Milk", "milk_dairy") for i in (0, 1, 2, 8, 9, 15, 16, 22, 23, 24)]
    assert not report(old+few)["findings"]
    more = few + [expense(i, 3400, "Milk", "milk_dairy") for i in (3, 10, 17, 25)]
    assert [f["kind"] for f in report(old+more)["findings"]] == ["well"]
