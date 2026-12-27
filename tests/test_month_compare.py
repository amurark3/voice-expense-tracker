"""What the month page draws: the months beside each other, the month before, and the day with the most."""
from contextlib import contextmanager
from datetime import date, datetime

import pytest

import app.guard
from app.money_month import window
from app.rules import INDIA
from tests.test_month import christmas, client, month, one_a_week, spend  # noqa: F401
from tests.test_money import manual

TODAY = date(2026, 12, 25)


@pytest.mark.parametrize("opened,start,end", [
    ("2026-12", "2026-07-01", "2026-12-25"), ("2026-07", "2026-07-01", "2026-12-25"),
    ("2026-06", "2026-01-01", "2026-06-30"), ("2026-01", "2026-01-01", "2026-06-30"),
    ("2025-12", "2025-07-01", "2025-12-31"), ("0001-01", "0001-01-01", "0001-06-30")])
def test_the_same_six_months_stay_while_stepping_through_them(opened, start, end):
    assert [str(day) for day in window(date.fromisoformat(opened + "-01"), TODAY)] == [start, end]


def test_a_sparse_book(client):
    spend(client, ("2026-07-04", 40000, "rent_society"), ("2026-07-20", 2636), ("2026-10-09", 2500),
          ("2026-12-14", 450, "eating_out"), ("2026-12-14", 90, "fuel"))
    found = month(client)
    assert [(m["month"][5:], m["spent"]) for m in found["money"]["months"]] == [
        ("07", 4263600), ("08", 0), ("09", 0), ("10", 250000), ("11", 0), ("12", 54000)]
    assert found["compare"] is None and found["money"]["report"] is None
    assert found["peak"] == dict(date="2026-12-14", amount=54000, category="eating_out")


def test_a_new_book_and_one_entry(client):
    empty = month(client)
    assert (empty["money"]["months"], empty["compare"], empty["peak"]) == ([], None, None)
    spend(client, ("2026-12-14", 450))
    assert month(client)["money"]["months"] == [dict(month="2026-12", spent=45000, income=0)]


def test_months_only_begin_with_the_book(client):
    spend(client, ("2026-11-05", 10))
    assert [m["month"] for m in month(client)["money"]["months"]] == ["2026-11", "2026-12"]
    manual(client, "pay", flow="income", item="Pay", kind="salary", amount=900, date="2026-09-01")
    months = month(client)["money"]["months"]
    assert (months[0], len(months)) == (dict(month="2026-09", spent=0, income=900), 4)
    assert month(client, "2026-09")["money"]["report"] == dict(spent=0, income=900, stayed=900)
    assert month(client)["money"]["report"] is None


def test_against_the_same_days(client):
    spend(client, *one_a_week("2026-11", 100), ("2026-11-03", 50, "fuel"), ("2026-11-28", 999, "fuel"),
          ("2026-12-02", 90), ("2026-12-11", 400, "eating_out"), ("2026-12-12", 10, "fuel"))
    against = month(client)["compare"]
    assert (against["month"], against["until"], against["then"], against["change"]) == ("2026-11", 25, 45000, 5000)
    assert against["categories"] == dict(other=40000, fuel=5000)
    assert against["most"] == "eating_out"
    assert against["rise"] == dict(category="eating_out", amount=40000)
    assert against["fall"] == dict(category="other", amount=31000)
    assert (len(against["now_days"]), len(against["then_days"])) == (25, 30)
    assert (against["now_days"][-1], against["then_days"][24], against["then_days"][-1]) == (50000, 45000, 144900)
    assert against["since"] == 11


def test_a_whole_month_and_who_was_ahead(client):
    spend(client, *one_a_week("2026-10", 10), *one_a_week("2026-11", 9))
    against = month(client, "2026-11")["compare"]
    assert (against["until"], against["change"], against["since"], against["rise"]) == (None, -400, None, None)
    assert against["most"] == "other"
    spend(client, ("2026-11-01", 100))
    assert month(client, "2026-11")["compare"]["since"] == 1


def test_no_category_is_blamed_for_less_than_half(client):
    spend(client, *one_a_week("2026-11", 1), *[("2026-12-05", 100, c) for c in ("fuel", "trips", "health")])
    against = month(client)["compare"]
    assert (against["most"], against["rise"]["category"]) == (None, "fuel")


def test_the_first_day_of_march_after_a_longer_month(client, monkeypatch):
    monkeypatch.setattr(app.guard, "arrival", lambda: datetime(2027, 3, 31, tzinfo=INDIA))
    with client.app.state.store._db() as db:
        list_id = db.execute("SELECT MAX(id) FROM lists").fetchone()[0]
    from app.rules import Action
    days = [("2027-02", d) for d in (1, 9, 16, 28)] + [("2027-03", 31)]
    client.app.state.store.apply(list_id, [Action("add", None, "tea", 100, "fuel", date.fromisoformat(f"{m}-{d:02}"))
                                           for m, d in days], "all")
    against = month(client)["compare"]
    assert (against["then"], against["change"], len(against["now_days"]), against["since"]) == (400, -300, 31, None)


def test_two_equal_days_have_no_winner_and_a_mixed_day_no_reason(client):
    spend(client, ("2026-12-02", 10), ("2026-12-03", 10))
    assert month(client)["peak"] is None
    spend(client, ("2026-12-04", 10, "fuel"), ("2026-12-04", 10, "trips"))
    assert month(client)["peak"] == dict(date="2026-12-04", amount=2000, category=None)


def test_a_made_up_category_that_fell_gets_its_name(client):
    spend(client, *one_a_week("2026-11", 1), ("2026-11-05", 500, "Goa trip"), ("2026-12-02", 1))
    found = month(client)
    assert found["compare"]["fall"]["category"] == "Goa trip"


def test_one_page_takes_no_more_reads_than_before(client):
    """The month, its sums, the first income, the receipts, the cards (3), the categories and the names."""
    spend(client, *one_a_week("2026-11"), ("2026-12-02", 1))
    store, sent = client.app.state.store, []
    real = store._db

    class Counted:
        def __init__(self, db):
            self.db = db

        def execute(self, *args):
            sent.append(args[0])
            return self.db.execute(*args)

        def __getattr__(self, name):
            return getattr(self.db, name)

    @contextmanager
    def counted(write=False):
        with real(write) as db:
            yield Counted(db)

    store._db = counted
    try:
        month(client)
    finally:
        store._db = real
    reads = [text for text in sent if any(table in text for table in ("entries", "income", "card_", "shown"))]
    assert len(reads) <= 9, reads
