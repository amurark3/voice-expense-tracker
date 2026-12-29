"""What a model says about a book is shown only when the entries bear it out."""
import json
from datetime import timedelta

import pytest

from app.i18n import LANGUAGES, placeholders, strings
from app.insight_rules import Rejected, possible, verified, verify
from app.insight_swaps import swaps
from app.insight_text import fault
from app.insights import SCHEMA, find, rules
from app.recording import handle
from app.rules import Action
from app.sarvam import BACKUP_MODEL, MAIN_MODEL, SarvamUnavailable
from app.store import Entry
from tests.calls import code, join, usage
from tests.fakes import FakeSarvam
from tests.test_goal_check import NOW, build  # noqa: F401

URL = "/api/habits/insights"
TODAY = NOW.date()
FRIDAY = (TODAY.weekday()-4) % 7  # days since the last one
# The office worker of the first trial. Ages in days.
ROWS = [(27, "rent", 9000, "rent_society"), (26, "rashan", 1450, "groceries"), (9, "rashan", 1450, "groceries"),
        *[(d, "Swiggy", a, "eating_out") for d, a in
          ((24, 260), (17, 280), (12, 310), (10, 300), (8, 320), (5, 330), (3, 340), (1, 320))],
        *[(d, "office lunch", 120, "eating_out") for d in (25, 24, 21, 20, 19, 18, 14, 13, 11, 7, 6, 4)],
        *[(d, "Uber", a, "local_travel") for d, a in ((24, 240), (18, 210), (12, 260), (10, 250), (5, 270), (3, 230))],
        *[(d, "metro", 40, "local_travel") for d in (25, 21, 20, 19, 14, 13, 11, 7, 6, 4)],
        (20, "Netflix", 649, "entertainment"), (16, "Hotstar", 299, "entertainment"), (2, "gym", 1500, "personal_care"),
        *[(FRIDAY+7*w, "Samosa", 90, "chai_snacks") for w in range(4)], (FRIDAY+2, "Samosa", 90, "chai_snacks")]


def book(rows=ROWS):
    return [Entry(n, 1, item, rupees*100, category, TODAY-timedelta(age), False, 1)
            for n, (age, item, rupees, category) in enumerate(rows, 1)]


BOOK = book()
FINDINGS, _ = rules(BOOK, TODAY)


def ids(*items, entries=BOOK):
    return [e.id for e in entries if e.item in items]


def claim(kind="together", items=("Uber", "Swiggy"), skip="Swiggy", fewer=4, when=None, action="Eat before you leave.", **more):
    return dict(kind=kind, ids=ids(*items), skip=ids(skip)[0], fewer=fewer, when=when, action=action, **more)


OVERLAP = claim("overlap", ("Netflix", "Hotstar"), "Hotstar", 1, action="Keep only one streaming app this month.")
INSTEAD = claim("instead", ("metro", "Uber"), "Uber", 2, action="Take the metro once instead.")
FRIDAYS = claim("time", ("Samosa",), "Samosa", 2, "fri", "Carry a snack from home on Friday.")


def test_the_good_findings_of_the_trial_hold():
    kept, refused = verified([claim(), OVERLAP, INSTEAD], BOOK, FINDINGS, TODAY)
    together, overlap, instead = [insight for _, insight in kept]
    assert not refused
    assert together.counts == (5, 6) and len(together.days) == 5 and together.saves == 135000
    assert overlap.saves == 29000 and instead.prices == (4000, 24500) and instead.saves == 43000


def test_a_weekday_that_carries_it():
    insight = verify(FRIDAYS, BOOK, [], TODAY)
    assert insight.counts == (4, 5) and {d.weekday() for d in insight.days} == {4}


def reason(wrong, findings=FINDINGS):
    with pytest.raises(Rejected) as caught:
        verify(wrong, BOOK, findings, TODAY)
    return str(caught.value)


@pytest.mark.parametrize("wrong,why", [
    (dict(FRIDAYS, when="thu"), "does not carry"),  # a Thursday that was a Friday
    (claim("time", ("Swiggy",), when="fri"), "does not carry"),  # "every Friday"
    (claim("time", ("Swiggy",), when=None), "no time"),
    (claim("together", ("Hotstar", "gym"), "gym", 1), "not something"),  # "skip the gym"
    (claim("together", ("rashan", "Swiggy")), "never spoken"),
    (claim("together", ("rent", "Swiggy"), "rent"), "never spoken"),
    (dict(claim(), ids=[9999, 4]), "made-up"),
    (dict(claim(), skip=9999), "made-up"),
    (dict(claim(), ids=[]), "no entries"),
    (dict(claim(), ids=["4"]), "no entries"),
    (dict(claim(), kind="vibes"), "unknown"),
    (claim(items=("Uber", "Swiggy", "metro")), "not about"),
    (claim(fewer=0), "fewer"), (claim(fewer=6), "fewer"), (claim(fewer=True), "fewer"),
    (claim("overlap", ("Netflix", "Uber"), "Netflix", 1), "same job"),
    (claim("instead", ("Swiggy", "Uber"), "Uber", 1), "stand in"),
    (claim("instead", ("metro", "Uber"), "metro", 1), "not something"),
])
def test_false_claims_are_refused(wrong, why):
    assert why in reason(wrong)


def test_what_a_rule_told_is_not_said_again():
    from app.habit_sums import Finding
    day = Finding("day", "5", [], 10000, weekday=5, evidence=[])
    assert reason(FRIDAYS, [day]) == "already told"
    small = Finding("small", "small", BOOK, 10000)
    assert reason(claim(), [small]) == "already told"


def test_no_more_than_three_and_each_once():
    kept, refused = verified([claim(), claim(skip="Uber", fewer=1), OVERLAP, INSTEAD, FRIDAYS], BOOK, [], TODAY)
    assert len(kept) == 3 and [why for _, why in refused] == ["the same thing twice", "too many"]
    assert SCHEMA["properties"]["insights"]["maxItems"] == 5


@pytest.mark.parametrize("action,why", [
    ("Save ₹500 on Uber days.", "unproven number"), ("Save a few rupees.", "money"), ("Skip 7 orders.", "unproven number"),
    ("Skip Swiggy every Friday.", "day"), ("Start in December.", "day"), ("Cook at home on weekends.", "day"),
    ("Skip the gym.", "something else"), ("Take the metro.", "something else"), ("Buy less milk.", "matters"),
    ("Skip your medicine.", "matters"), ("Stop wasting money.", "scolds"), ("You should cook.", "scolds"),
    ("Eat <b>first</b>.", "markup"), ("घर पर खाएँ।", "script"), ("word "*21, "too long"), ("", "no sentence"), (None, "no sentence")])
def test_a_sentence_with_anything_unproven_goes(action, why):
    assert why in fault(action, verify(claim(), BOOK, FINDINGS, TODAY), BOOK, TODAY, "en-IN")


@pytest.mark.parametrize("language,action", [("en-IN", "Eat before you leave, and skip Swiggy."), ("hi-IN", "Uber वाले दिन घर से खाकर निकलें।"),
                                             ("ta-IN", "Uber போகும் முன் வீட்டில் சாப்பிடுங்கள்.")])
def test_a_plain_step_stays(language, action):
    insight = verify(claim(), BOOK, FINDINGS, TODAY)
    assert fault(action, insight, BOOK, TODAY, language) is None
    assert "script" in fault("Swiggy skip பண்ணுங்க, வீட்டில் சாப்பிடுங்கள்.", insight, BOOK, TODAY, "ta-IN")
    assert fault("शुक्रवार को घर पर खाएँ।", insight, BOOK, TODAY, "hi-IN") == "an unproven day"


def test_every_language_has_the_same_gaps():
    keys = [key for key in strings("en-IN") if key.startswith("insight_")]
    assert len(keys) == 24
    for language in LANGUAGES:
        for key in keys:
            assert sorted(placeholders(strings(language)[key])) == sorted(placeholders(strings("en-IN")[key])), (language, key)


def test_swaps_never_count_a_purchase_twice():
    kept = [insight for _, insight in verified([claim(), INSTEAD, OVERLAP], BOOK, FINDINGS, TODAY)[0]]
    found = swaps(kept, FINDINGS, "en-IN")
    assert len(found) == 3 and found[0] == dict(id=kept[0].id, label="Skip Swiggy once a week", saves=1350)
    targets = {i.id: {e.id for e in i.claims} for i in kept} | {f.id: {e.id for e in f.rows} for f in FINDINGS}
    used = [number for swap in found for number in targets[swap["id"]]]
    assert len(used) == len(set(used))


# Through the app

def fill(client, rows=ROWS):
    actions = [Action("add", None, item, rupees*100, category, TODAY-timedelta(age)) for age, item, rupees, category in rows]
    client.app.state.store.apply(1, actions, "seed")
    return client.app.state.store.entries_between(1, TODAY-timedelta(99), TODAY)


def reply_for(entries, *wanted):
    """The same claims with the ids that this store gave."""
    names = {e.id: e.item for e in BOOK}
    real = lambda item: [e.id for e in entries if e.item == item]  # noqa: E731
    return [dict(c, ids=[i for name in dict.fromkeys(names[i] for i in c["ids"]) for i in real(name)],
                 skip=real(names[c["skip"]])[0]) for c in wanted]


@pytest.fixture
def app(make, monkeypatch):
    monkeypatch.setattr("app.guard.arrival", lambda: NOW)

    def start(*wanted, language="en-IN", **options):
        fake = FakeSarvam(**options.pop("fake", {}))
        client = make(fake, **options)
        join(client, language)
        entries = fill(client)
        if wanted:
            fake.insights = reply_for(entries, *wanted)
        return client, fake
    return start


def read(client, **params):
    reply = client.get(URL, params=params)
    assert reply.status_code == 200
    return reply.json()["data"]


def test_the_page_gets_facts_from_us_and_a_step_from_the_model(app):
    client, fake = app(claim(), OVERLAP)
    data = read(client)
    first, second = data["insights"]
    assert set(first) == set("id kind title fact action swap saves yearly finding entries days".split())
    assert first["fact"] == "On 5 of 6 Uber days you also spent on Swiggy." and first["action"] == "Eat before you leave."
    assert (first["swap"], first["saves"], first["yearly"]) == ("Skip Swiggy once a week", 1350, 16200)
    assert len(first["days"]) == 5 and len(first["entries"]) == 10
    habits = client.get("/api/habits").json()["data"]
    assert first["finding"] in {f["id"] for f in habits["findings"]}
    assert second["swap"] == "One of Netflix or Hotstar" and data["ready"] and data["swaps"]
    messages, _, model = fake.looked[0]
    sent = json.loads(messages[1]["content"])
    assert model == MAIN_MODEL and set(sent["expenses"][0]) == {"id", "day", "item", "rupees", "category"}
    assert not {"rent", "rashan"} & {e["item"] for e in sent["expenses"]}


def test_kept_until_the_book_or_the_language_changes(app):
    client, fake = app(claim())
    assert read(client) == read(client) and len(fake.looked) == 1 and usage(client, "insights") == 1
    join(client, "hi-IN")
    assert "Swiggy" in read(client)["insights"][0]["fact"] and len(fake.looked) == 2
    entry = next(e for e in client.app.state.store.entries_between(1, TODAY-timedelta(99), TODAY) if e.item == "Hotstar")
    assert client.delete(f"/api/entries/{entry.id}", params={"request_id": "gone"}).status_code == 200
    read(client)
    assert len(fake.looked) == 3


@pytest.mark.parametrize("steps", [False, None])
def test_our_own_step_when_the_check_doubts_it_or_is_down(app, steps):
    client, _ = app(claim(), fake=dict(steps=steps))
    assert read(client)["insights"][0]["action"] == "On the next Uber day, try going without Swiggy."


def test_a_bad_sentence_is_replaced_and_never_sent_to_the_check(app):
    client, fake = app(claim(action="Skip it every Friday and save ₹900."))
    assert "Uber day" in read(client)["insights"][0]["action"] and not fake.stepped


def test_the_backup_steps_in_and_then_nothing_is_ready(app):
    client, fake = app()
    down = read(client)
    assert (down["insights"], down["ready"]) == ([], False) and down["swaps"]
    assert [model for *_, model in fake.looked] == [MAIN_MODEL, BACKUP_MODEL]
    good = reply_for(client.app.state.store.entries_between(1, TODAY-timedelta(99), TODAY), claim())
    fake.insights = lambda model: good if model == BACKUP_MODEL else None
    assert read(client)["insights"] and read(client)["ready"]


@pytest.mark.parametrize("bad", ["not json", "[]", "{}", '{"insights": 3}', '{"insights": [3, null, {}]}', "null"])
def test_a_useless_reply_is_an_empty_list(app, bad):
    client, fake = app(fake=dict(insights=bad))
    assert read(client)["insights"] == [] and read(client)["ready"] and len(fake.looked) == 1


def test_limits_and_a_busy_model_are_no_error(app):
    client, fake = app(claim(), insights_per_day=0)
    assert read(client)["ready"] is False and not fake.looked
    with client.app.state.work.one("insights", 1):
        assert read(client)["ready"] is False


def test_a_book_without_a_pattern_costs_nothing(app):
    client, fake = app()
    plain = book([(age, "chai", 20, "chai_snacks") for age in range(0, 28, 2)])
    assert not possible(plain, rules(plain, TODAY)[0], TODAY)
    assert find(fake, client.app.state.store, 1, plain, TODAY, "en-IN").ready and not fake.looked


@pytest.mark.parametrize("language", LANGUAGES)
def test_the_example_needs_no_book_and_no_model(make, language):
    fake = FakeSarvam(fail=True)
    client = make(fake)
    data = read(client, example=1, language=language)
    assert [i["kind"] for i in data["insights"]] == ["together", "overlap", "instead"] and data["ready"]
    assert len(data["swaps"]) == 3 and not fake.looked
    assert not any("{" in text for i in data["insights"] for text in (i["title"], i["fact"], i["action"], i["swap"]))
    assert code(client.get(URL), 401) == "no_visitor"
    assert code(client.get(URL, params=dict(example=1, language="xx")), 422) == "invalid"


def test_the_calendar_knows_the_largest_purchases_of_each_day(app):
    client, _ = app()
    days = client.get("/api/habits").json()["data"]["days_detail"]
    assert len(days) == 28 and days[-1]["date"] == str(TODAY)
    assert days[3] == dict(date=str(TODAY-timedelta(24)), total=620, top=[
        dict(item="Swiggy", amount=260), dict(item="Uber", amount=240), dict(item="office lunch", amount=120)])


def test_talk_adds_the_insight_after_the_finding(app):
    client, fake = app(claim())
    store = client.app.state.store
    said = handle(store, fake, 1, "where can I save?", "en-IN", "a", NOW)
    assert said.answer.startswith("Swiggy") and "On 5 of 6 Uber days you also spent on Swiggy. On the next Uber day" in said.answer
    assert fake.looked[0][1] == 3 and len(fake.looked) == 1  # no backup while someone waits
    why = handle(store, fake, 1, "why?", "en-IN", "b", NOW)
    assert "Uber days" not in why.answer and why.answer.startswith("Swiggy")


def test_talk_answers_as_before_when_the_model_is_down(app):
    client, fake = app()
    said = handle(client.app.state.store, fake, 1, "where can I save?", "en-IN", "a", NOW)
    assert said.kind == "ask" and "Uber days" not in said.answer


def test_what_the_page_found_is_spoken_without_a_new_request(app):
    client, fake = app(claim())
    read(client)
    said = handle(client.app.state.store, fake, 1, "where can I save?", "en-IN", "a", NOW)
    assert "Eat before you leave." in said.answer and len(fake.looked) == 1


def test_a_slow_model_is_an_outage(app):
    def slow(model):
        raise SarvamUnavailable("ask: ReadTimeout", retryable=True)
    client, _ = app(fake=dict(insights=slow))
    assert read(client)["ready"] is False


# From the live run over eight books

def small(*rows):
    entries = book(rows)

    def make_claim(kind, items, skip, fewer=2, when=None, action="Eat before you leave."):
        return dict(kind=kind, ids=ids(*items, entries=entries), skip=ids(skip, entries=entries)[0], fewer=fewer, when=when, action=action)
    return entries, make_claim


def test_one_insight_for_each_thing_to_have_less_of():
    snack = [(d, "Samosa", 60, "chai_snacks") for d in (FRIDAY, FRIDAY+7, FRIDAY+14, FRIDAY+21, FRIDAY+2)]
    entries, told = small(*[(d, "cinema", 600, "entertainment") for d in (2, 9, 16, 24)],
                          *[(d, "Swiggy", 700, "eating_out") for d in (2, 9, 16)], *snack)
    when = next(d for d in ("mon", "tue", "wed", "thu", "fri", "sat", "sun") if d == (TODAY-timedelta(2)).strftime("%a").lower())
    time = told("time", ("cinema",), "cinema", when=when)
    pair = told("together", ("Swiggy", "cinema"), "cinema")
    friday = told("time", ("Samosa",), "Samosa", when="fri")
    kept, refused = verified([time, pair, friday], entries, [], TODAY)
    assert [i.kind for _, i in kept] == ["together", "time"] and kept[1][1].names[1] == "Samosa"
    assert refused == [(time, "the same thing twice")]


def test_of_two_about_the_same_ride_the_swap_for_another_stays():
    ride = claim(items=("Uber", "Swiggy"), skip="Uber", fewer=2)
    kept, refused = verified([INSTEAD, OVERLAP, ride], BOOK, [], TODAY)
    assert [i.kind for _, i in kept] == ["instead", "overlap"] and refused[0][0] == ride


def test_a_time_on_the_days_of_a_pair_is_no_news():
    entries, told = small(*[(d, "movie", 220, "entertainment") for d in (3, 10, 17, 24)],
                          *[(d, "Zomato", 200, "eating_out") for d in (3, 6, 10, 13, 17, 20, 24)])
    when = (TODAY-timedelta(3)).strftime("%a").lower()
    time, pair = told("time", ("movie",), "movie", when=when), told("together", ("movie", "Zomato"), "Zomato")
    kept, refused = verified([time, pair], entries, [], TODAY)
    assert [i.kind for _, i in kept] == ["together"] and refused == [(time, "the days of a pair")]
    assert len(verified([time], entries, [], TODAY)[0]) == 1


@pytest.mark.parametrize("typed,title,label", [("bus", "Bus instead of Ola", "Bus on 2 Ola days"), ("eBus", "eBus instead of Ola", "eBus on 2 Ola days")])
def test_an_english_sentence_starts_with_a_capital(typed, title, label):
    from app.insight_text import view
    entries, told = small(*[(d, typed, 25, "local_travel") for d in (5, 8, 11, 16)], *[(d, "Ola", 280, "local_travel") for d in (1, 7, 12, 18)])
    insight = verify(told("instead", (typed, "Ola"), "Ola"), entries, [], TODAY)
    assert (view(insight, "en-IN")["title"], view(insight, "en-IN")["swap"]) == (title, label)
    assert typed in view(insight, "hi-IN")["title"]


def test_a_fact_that_starts_with_the_thing_has_a_capital_too():
    from app.insight_text import view
    entries, told = small(*[(d, "Metro", 25, "local_travel") for d in (5, 8, 11, 16)], *[(d, "uber", 280, "local_travel") for d in (1, 7, 12, 18)])
    assert view(verify(told("instead", ("Metro", "uber"), "uber"), entries, [], TODAY), "en-IN")["fact"].startswith("Uber costs you")


@pytest.mark.parametrize("language,action", [
    ("hi-IN", "Swiggy और Uber एक साथ कम मंगवाएं।"), ("en-IN", "Cut down on Uber and Swiggy."), ("en-IN", "Have a little less of both."),
    ("en-IN", "Order less Swiggy, Uber this week."), ("te-IN", "Uber మరియు Swiggy రెండూ ఒకేసారి తగ్గించుకోండి."),
    ("kn-IN", "ಸ್ವಿಗ್ಗಿ ಮತ್ತು ಉಬರ್ ಎರಡನ್ನೂ ಒಂದೇ ದಿನ ಬಳಸಬೇಡಿ.")])
def test_less_of_both_is_not_what_the_saving_says(language, action):
    assert fault(action, verify(claim(), BOOK, FINDINGS, TODAY), BOOK, TODAY, language) == "less of both"


@pytest.mark.parametrize("action", ["Try skipping Swiggy when you take an Uber.", "Skip Swiggy and eat at home before the Uber."])
def test_naming_both_is_fine_when_only_one_goes(action):
    assert fault(action, verify(claim(), BOOK, FINDINGS, TODAY), BOOK, TODAY, "en-IN") is None


def test_the_check_is_asked_about_both_and_two_services_may_be_named(app):
    assert fault("Keep Netflix or Hotstar, not both.", verify(OVERLAP, BOOK, FINDINGS, TODAY), BOOK, TODAY, "en-IN") is None
    client, fake = app(claim())
    read(client)
    assert "both" in fake.stepped[0][1]["harm_0"]
