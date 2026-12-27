"""GET /api/month, on SQLite and on Postgres."""
from contextlib import contextmanager
from datetime import date, datetime

import pytest

import app.guard
from app.month import LISTED
from app.month_compare import STARTED_BY
from app.rules import INDIA, Action
from tests.calls import code, join

NOW = datetime(2026, 12, 25, 10, tzinfo=INDIA)


@pytest.fixture(autouse=True)
def christmas(monkeypatch):
    monkeypatch.setattr(app.guard, "arrival", lambda: NOW)


@pytest.fixture
def client(make):
    client = make()
    join(client)
    return client


def spend(client, *expenses):
    """Each is (day, rupees) or (day, rupees, category), saved for the client that joined last."""
    with client.app.state.store._db() as db:
        list_id = db.execute("SELECT MAX(id) FROM lists").fetchone()[0]
    actions = [Action("add", None, f"thing {n}", round(rupees * 100), (*more, "other")[0], date.fromisoformat(day))
               for n, (day, rupees, *more) in enumerate(expenses, 1)]
    client.app.state.store.apply(list_id, actions, f"spend {len(actions)} {actions[0].day}")


def one_a_week(month, rupees=1):
    """One expense in each part of a month, so that it counts as kept throughout."""
    return [(f"{month}-{day}", rupees) for day in ("02", "10", "17", "24")]


def month(client, asked=None):
    reply = client.get("/api/month", params={} if asked is None else {"month": asked})
    assert reply.status_code == 200, reply.text
    return reply.json()["data"]


def previous(client, asked=None):
    """What the month before came to, in rupees, or None when it cannot be compared."""
    against = month(client, asked)["compare"]
    return against and against["then"] / 100


def test_adds_up_days_and_categories(client):
    spend(client, ("2026-12-01", 100.25, "fuel"), ("2026-12-01", 50, "Goa trip"), ("2026-12-25", 49.75, "Goa trip"),
          ("2026-11-30", 7), ("2026-11-02", 5))
    found = month(client)
    assert (found["month"], found["today"], found["total"]) == ("2026-12", "2026-12-25", 200)
    assert found["days"] == [{"date": "2026-12-01", "amount": 150.25}, {"date": "2026-12-25", "amount": 49.75}]
    assert found["categories"] == [{"category": "fuel", "amount": 100.25}, {"category": "Goa trip", "amount": 99.75}]
    assert [e["item"] for e in found["entries"]] == ["thing 3", "thing 2", "thing 1"]
    assert found["entries"][0] == {"id": 3, "item": "thing 3", "amount": 49.75, "category": "Goa trip",
                                   "date": "2026-12-25"}
    assert found["more"] is False


def test_equal_categories_go_by_name(client):
    spend(client, ("2026-12-01", 5, "trips"), ("2026-12-01", 5, "fuel"))
    assert [c["category"] for c in month(client)["categories"]] == ["fuel", "trips"]


def test_this_month_is_compared_up_to_the_same_day(client):
    spend(client, *one_a_week("2026-11"), ("2026-11-25", 10), ("2026-11-26", 1000), ("2026-10-31", 1), ("2026-12-02", 3))
    assert previous(client) == 14


def test_a_finished_month_is_compared_with_the_whole_month_before(client):
    spend(client, *one_a_week("2026-10"), ("2026-10-01", 1), ("2026-10-31", 2), ("2026-11-30", 5))
    assert previous(client, "2026-11") == 7


def test_someone_who_started_part_way_through_last_month_gets_no_comparison(client):
    spend(client, *[(f"2026-11-{day}", 200) for day in range(20, 31)],
          *[(f"2026-12-{day:02}", 200) for day in range(1, 26)])
    assert previous(client) is None
    # November, compared with an October before the first expense.
    assert previous(client, "2026-11") is None


def test_one_forgotten_expense_of_last_month_brings_no_comparison(client):
    spend(client, ("2026-12-01", 25000))
    assert previous(client) is None
    spend(client, ("2026-11-10", 200))
    assert previous(client) is None


@pytest.mark.parametrize("day,compared", [(1, 200), (STARTED_BY, 200), (STARTED_BY + 1, None)])
def test_the_first_days_of_last_month_are_early_enough(client, day, compared):
    spend(client, (f"2026-11-{day:02}", 170), *[(f"2026-11-{later:02}", 10) for later in (9, 15, 22)],
          ("2026-12-02", 3))
    assert previous(client) == compared


def test_an_older_first_expense_keeps_the_comparison(client):
    spend(client, ("2026-09-15", 1), ("2026-11-07", 70), ("2026-11-14", 1), ("2026-11-21", 1), ("2026-11-30", 9))
    assert previous(client) == 72


@pytest.mark.parametrize("before", [
    [("2026-11-01", 15000)],
    [("2026-10-01", 15000), ("2026-11-01", 15000)],
    [("2026-11-01", 15000), *[(f"2026-11-{day}", 200) for day in range(20, 31)]],
    [("2026-10-05", 90), *[(f"2026-11-{day}", 200) for day in range(20, 31)]]],
    ids=["only rent", "two rents", "rent and a late start", "an older one and a late start"])
def test_a_month_that_was_not_kept_throughout_is_not_compared(client, before):
    spend(client, *before, *one_a_week("2026-12", 500))
    assert previous(client) is None


@pytest.mark.parametrize("missing", range(4))
def test_a_week_without_expenses_leaves_the_month_uncompared(client, missing):
    spend(client, ("2026-10-01", 1), *[e for n, e in enumerate(one_a_week("2026-11")) if n != missing])
    assert previous(client) is None


def test_the_comparison_does_not_wait_for_the_later_weeks(client, monkeypatch):
    monkeypatch.setattr(app.guard, "arrival", lambda: datetime(2026, 12, 4, tzinfo=INDIA))
    spend(client, *one_a_week("2026-11", 5))
    assert previous(client) == 5


def test_nothing_before_is_not_zero(client, monkeypatch):
    monkeypatch.setattr(app.guard, "arrival", lambda: datetime(2026, 12, 1, tzinfo=INDIA))
    spend(client, ("2026-10-31", 1), *one_a_week("2026-11"))
    assert previous(client) is None


@pytest.mark.parametrize("now,compared", [("2027-03-31", 10), ("2027-03-28", 10), ("2027-03-27", 6)])
def test_a_shorter_month_before(client, monkeypatch, now, compared):
    monkeypatch.setattr(app.guard, "arrival", lambda: datetime.fromisoformat(now).replace(tzinfo=INDIA))
    spend(client, ("2026-12-01", 1), ("2026-12-02", 1), ("2026-12-03", 1), *one_a_week("2026-12"))
    with client.app.state.store._db() as db:
        for number, (day, _) in enumerate(one_a_week("2027-02"), 4):
            db.execute(f"UPDATE entries SET day='{day}' WHERE item='thing {number}'")
        db.execute("UPDATE entries SET day='2027-02-27', amount_paise=200 WHERE item='thing 1'")
        db.execute("UPDATE entries SET day='2027-02-28', amount_paise=400 WHERE item='thing 2'")
    assert previous(client) == compared


def test_january_follows_december(client, monkeypatch):
    monkeypatch.setattr(app.guard, "arrival", lambda: datetime(2027, 1, 5, tzinfo=INDIA))
    spend(client, *one_a_week("2026-12"), ("2026-12-03", 7), ("2026-12-06", 9))
    found = month(client)
    assert (found["month"], found["compare"]["then"], found["total"], found["entries"]) == ("2027-01", 800, 0, [])


def test_which_months_can_be_opened(client):
    empty = month(client)
    # One month back is always open, so that a new visitor can fill it in.
    assert (empty["first"], empty["last"]) == ("2026-11", "2026-12")
    assert (empty["days"], empty["categories"], empty["compare"]) == ([], [], None)
    spend(client, ("2025-03-09", 8))
    assert [month(client, m)["first"] for m in ("2026-12", "2025-03", "2024-01")] == ["2025-03"] * 3


def test_the_first_month_there_is(client):
    spend(client, ("0001-01-02", 8))
    found = month(client, "0001-01")
    assert (found["total"], found["compare"], found["first"]) == (8, None, "0001-01")


def test_a_long_list_is_cut_but_totals_are_not(client):
    spend(client, *[("2026-12-03", 1)] * (LISTED + 1), ("2026-12-02", 1))
    found = month(client)
    assert (len(found["entries"]), found["more"], found["total"]) == (LISTED, True, LISTED + 2)
    assert found["entries"][0]["id"] == LISTED + 1


def test_exactly_a_full_list_is_not_cut(client):
    spend(client, *[("2026-12-03", 1)] * LISTED)
    assert month(client)["more"] is False


@pytest.mark.parametrize("asked", ["2027-01", "2026-13", "2026-00", "2026-1", "2026-12-01", "", "x", "0000-01",
                                   "२०२६-12", "2026-12\n", "2026-12\0"])
def test_bad_and_future_months(client, asked):
    assert code(client.get("/api/month", params={"month": asked}), 422) == "invalid"


def test_only_your_own_list(client, make):
    spend(client, ("2026-12-01", 100))
    other = make()
    assert code(other.get("/api/month"), 401) == "no_visitor"
    join(other)
    found = month(other)
    assert (found["total"], found["entries"], found["first"]) == (0, [], "2026-11")
    assert month(client)["total"] == 100


def test_asks_the_database_once(client):
    store = client.app.state.store
    sent, real = [], store._db

    class Counted:
        def __init__(self, db):
            self.db = db

        def execute(self, *args):
            sent.append(args)
            return self.db.execute(*args)

    @contextmanager
    def counted(write=False):
        with real(write) as db:
            yield Counted(db)

    store._db = counted
    try:
        store.month(1, (NOW.date(), NOW.date()), (NOW.date(), NOW.date()), LISTED)
    finally:
        store._db = real
    assert len(sent) == 1
