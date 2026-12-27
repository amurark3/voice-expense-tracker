"""Every made-up export gives the same payments, with nothing to check and no number in a name."""
import re
from datetime import date

import pytest

from app.statement_files import file_rows
from app.statement_rows import prepare
from tests.bank_samples import APPS, BANKS, CASH, FULL, PERSON, SALARY, SHOP, SWIGGY
from tests.calls import join
from tests.test_statement_api import draft, save

TODAY = date(2025, 5, 10)


def read(data):
    rows, warning = prepare(file_rows(data), TODAY)
    return sorted(rows, key=lambda r: r["date"]), warning


def check(rows, expected):
    assert [(int(r["date"][-2:]), r["amount"], r["credit"]) for r in rows] == [(d, p, i) for d, _, p, i, _ in expected]
    for row, (_, name, _, _, reason) in zip(rows, expected):
        assert row["item"].startswith(name[:9]), row["item"]
        assert row["reason"] == ("incoming" if row["credit"] else reason)
        assert not row["check"] and not re.search(r"\d|@", row["item"])


@pytest.mark.parametrize("name", BANKS)
def test_bank(name):
    rows, warning = read(BANKS[name]())
    check(rows, FULL)
    assert not warning and rows[1]["item"] == "Swiggy"


@pytest.mark.parametrize("name", APPS)
def test_app(name):
    rows, warning = read(APPS[name]())
    check(rows, [SWIGGY, PERSON, SHOP])
    assert not warning


def test_the_same_payment_has_one_source_in_every_file_of_a_bank():
    """The balance tells the payment apart, whichever file it is read from."""
    left, right = ({r["source"] for r in read(BANKS[name]())[0]} for name in ("hdfc", "hdfc_text"))
    assert left == right and len(left) == 5


def test_there_are_enough():
    assert len(BANKS) + len(APPS) >= 14 and CASH in FULL and SALARY in FULL


def test_a_second_file_of_the_same_days_adds_nothing(make):
    client = make()
    join(client)
    first = draft(client, BANKS["hdfc"]())
    chosen = [r for r in first if r["selected"]]
    assert [r["item"] for r in chosen] == ["Swiggy", "Ravi Kumar", "Dmart"]
    assert len(save(client, chosen).json()["data"]["changes"]) == 3
    again = draft(client, BANKS["hdfc_text"]())
    assert not [r for r in again if r["selected"] and r["flow"] == "expense"]
    assert [r["reason"] for r in again if r["item"] in ("Swiggy", "Ravi Kumar", "Dmart")] == ["saved"] * 3
    assert not save(client, [r for r in again if r["reason"] == "saved"], "two").json()["data"]["changes"]


def test_the_bank_and_the_app_show_the_same_payment(make):
    client = make()
    join(client)
    save(client, [r for r in draft(client, BANKS["sbi"]()) if r["selected"]])
    for row in draft(client, APPS["paytm"]()):
        assert row["reason"] == "duplicate" and not row["selected"]
