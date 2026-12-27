from contextlib import contextmanager
from datetime import timedelta

import pytest

from app.rules import Action
from tests.test_goal_check import NOW, build  # noqa: F401
from tests.test_pots import add, book, data


def expenses(store, names, category="eating_out", ago=0):
    actions = [Action("add", None, name, 7500, category, NOW.date() - timedelta(days=ago)) for name in names]
    store.apply(1, actions, str(ago) + category)


@pytest.mark.parametrize("names", [
    ["SWIGGY", "Swiggy Foods", "Swiggy Food Delivery", "Swiggy Limited"],
    ["Zomato", "ZOMATO LTD", "Zomato food order", "Zomato Pvt Ltd"],
    *[line.split() for line in [
        "स्विगी সুইগি ஸ்விக்கி స్విగ్గీ", "સ્વિગી ಸ್ವಿಗ್ಗಿ സ്വിഗ്ഗി ਸਵਿਗੀ ସ୍ୱିଗି",
        "ज़ोमैटो जोमॅटो জোম্যাটো ஸொமாட்டோ జొమాటో", "ઝોમેટો ಜೊಮಾಟೊ സൊമാറ്റോ ਜ਼ੋਮੈਟੋ ଜୋମାଟୋ"]],
    *[[name] * 4 for name in ["Café Coffee Day", "Starbucks", "Domino’s Pizza", "Chaayos", "EatSure",
                               "Third Wave Coffee", "Blue Tokai", "Food delivery", "KFC", "McDonald's"]]])
def test_delivery_and_cafes(build, names):
    c = build(goal=False)
    add(c, "phone", monthly=300)
    expenses(c.app.state.store, names)
    tip = book(c)["tip"]
    assert tip["item"] in names and tip["sooner"] == 15 and tip["adds"] == 150


def test_groceries_and_protected_purchases_never_get_a_tip(build):
    c = build(goal=False)
    add(c, "phone", monthly=300)
    store = c.app.state.store
    names = ["Swiggy Instamart", "Zepto Cafe", "Blinkit", "Instamart", "Swiggy grocery",
             "Swiggy One bill", "Swiggy gift", "Zomato medicine", "Starbucks gift card", "Zomato tobacco",
             "coffee cigarettes", "Zomato beer", "स्विगी दवा", "സ്വിഗ്ഗി ഇൻസ്റ്റാമാർട്ട്", "Zomato electricity bill"]
    expenses(store, names * 4)
    for category in ("health", "groceries", "gifts", "bills", "tobacco"):
        expenses(store, ["Swiggy"] * 4, category)
    assert not book(c)["tip"]


def test_week_reads_pots_and_thirty_day_tips_in_five_statements(build, monkeypatch):
    c = build()
    store = c.app.state.store
    add(c, monthly=300, saved=100)
    expenses(store, ["Zomato"] * 4, ago=29)
    expenses(store, ["coffee"], ago=0)
    expected = book(c)
    queries = []
    original = store._db

    @contextmanager
    def counted(*args, **kwargs):
        with original(*args, **kwargs) as db:
            class Counted:
                def execute(self, query, *values):
                    queries.append(query)
                    return db.execute(query, *values)
            yield Counted()

    monkeypatch.setattr(store, "_db", counted)
    week = data(c.get("/api/week"))
    assert len(queries) <= 5
    assert week["goals"] == expected and expected["tip"]["item"] == "Zomato"
    assert len(week["entries"]) == 1 and week["total"] == 75


@pytest.mark.parametrize("names", [
    ["Swiggy dinner", "Swiggy lunch", "Swiggy Online Food Delivery", "Swiggy food orders"],
    ["जोमेटो", "ज़ोमेटो", "జొమాటొ", "ஜோமேட்டோ"],
    ["Tata Starbucks", "Starbucks Coffee", "Starbucks", "Starbucks Pvt. Ltd."],
    ["फूड डिलीवरी", "ফুড ডেলিভারি", "ஃபுட் டெலிவரி", "ഫുഡ് ഡെലിവറി"]])
def test_known_food_descriptions_group_without_accepting_free_text(names, build):
    c = build(goal=False)
    add(c, "Phone", monthly=300)
    expenses(c.app.state.store, names)
    assert book(c)["tip"]["adds"] == 150


def test_tip_shows_the_same_saving_as_the_habits_page(build):
    """Two pages must not name two figures for one habit."""
    c = build(goal=False)
    add(c, "Goa trip", target=50000, monthly=11000)
    today = NOW.date()
    c.app.state.store.apply(1, [
        *[Action("add", None, "Swiggy", 28000 + 3700 * i, "eating_out", today - timedelta(days=2 + 3 * i)) for i in range(9)],
        *[Action("add", None, "milk", 3400, "milk_dairy", today - timedelta(days=i)) for i in range(27)]], "month")
    lead = data(c.get("/api/habits"))["findings"][0]
    tip = book(c)["tip"]
    assert lead["name"] == "Swiggy" and lead["saves"] >= 1000
    assert tip["adds"] == tip["saves"] == lead["saves"]
    assert f"{lead['saves']:,.0f}" in tip["text"]
