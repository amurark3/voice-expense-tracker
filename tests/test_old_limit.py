"""The monthly limit is gone for people. A row from before stays in the database, unseen, and its changes still undo."""
import json
import re
import shutil

import pytest

from app.i18n import HINGLISH, LANGUAGES, strings
from app.story import script
from tests.calls import write
from tests.fakes import CHAI, done, wish
from tests.old_limit import limit_of, set_limit
from tests.test_accounts import ANNA, browser
from tests.test_goal_check import NOW, build, check  # noqa: F401
from tests.test_goal_talk import DAY
from tests.test_page import html, script_text
from tests.test_pots import add, data

# The monthly limit in the words it had: its page, its sheet, the piggy bank and what was left for today. In the other
# languages "gullak" is also the pot of a named goal, so there its sentences are recognised by their keys.
TRACES = re.compile(r"piggy ?bank|spending limit|what i can spend|set a limit|left (?:for|to spend) today|today.s limit|"
                    r"this month's limit|save ₹?2,?000|gullak", re.I)
KEYS = re.compile(r"\b(?:savings_(?!change|remove|failed|gold)\w+|goal_slip_\w+|goals_(?:limit|left|fits|keep|numbers)|"
                  r"goal_(?:set|holds|empty|left|over|used_up|all_gone|none|invite|offer|reached|partly|removed|next|can|cannot|"
                  r"better_not|too_big|ask_money|ask_saving|then_\w+)|pots_(?:offer|fits)|buy_(?:takes|example))\b")


def test_no_page_script_or_style_leads_to_it():
    page = html() + script_text()
    assert not KEYS.search(page) and not TRACES.search(page)
    for trace in ("menu-savings", 'id="savings', "goal-sheet", "goal-saving", "buy-table", "goal_note"):
        assert trace not in page, trace


@pytest.mark.parametrize("language", LANGUAGES)
def test_no_text_of_any_language_speaks_of_it(language):
    words = strings(language)
    assert not [key for key in words if KEYS.fullmatch(key)]
    assert not [key for key, text in words.items() if TRACES.search(text) and not (language == HINGLISH and "gullak" in text.lower())]
    told = script(language)
    assert not [part for part in told if "gullak" in part]
    # What he may say to someone who wants to save, or asks what they can still spend.
    assert words["chat_save"] == words["convo_save"]
    assert not re.search(r"[0-9०-९০-৯૦-૯୦-୯౦-౯೦-೯൦-൯௦-௯੦-੯]", words["chat_save"])


@pytest.mark.parametrize("language", LANGUAGES)
def test_someone_who_had_a_limit_sees_and_hears_nothing_of_it(build, language):  # noqa: F811
    client = build(done(CHAI), wish("status"), wish("afford", price=4000, item="lamp"), wish("set", saving=2000), wish("remove"))
    store = client.app.state.store
    kept = limit_of(store, 1)
    client.put("/api/settings", json={"language": language})
    seen = [write(client, "chai 40", "a"), client.get("/api/week"), client.get("/api/goals"), check(client, 300, thing="lamp"),
            client.post("/api/summary")]
    seen += [write(client, text, f"r{n}") for n, text in enumerate(("how much is left", "lamp 4000?", "keep money aside", "remove it"))]
    seen.append(client.get("/api/chat"))
    for reply in seen:
        assert reply.status_code == 200
        body = reply.json()["data"]
        assert not {"savings", "month", "goal_note", "now", "after"} & set(body or ())
        text = json.dumps(body, ensure_ascii=False)
        assert not TRACES.search(text), text[:300]
        for amount in ("6000", "6,000", "3000", "3,000", "2960", "2,960", "460"):
            assert amount not in text, text[:300]
    assert limit_of(store, 1) == kept


def test_its_routes_are_gone(build):  # noqa: F811
    client = build()
    assert client.get("/api/goal").status_code in (404, 405)
    assert client.put("/api/goal", json={"saving": 3000, "money": 6000, "request_id": "x"}).status_code in (404, 405)
    assert client.delete("/api/goal?request_id=y").status_code in (404, 405)


def test_an_old_change_still_undoes(build):  # noqa: F811
    client = build(goal=False)
    store = client.app.state.store
    first = set_limit(store, 1, DAY, saving=1000, request="one")
    second = set_limit(store, 1, DAY, saving=2000, request="two")
    assert client.post(f"/api/batches/{first}/undo").status_code == 409
    for batch, saving in ((second, 100_000), (first, None)):
        assert client.post(f"/api/batches/{batch}/undo").status_code == 200
        row = limit_of(store, 1)
        assert (row and row["saving"]) == saving


def test_an_old_turn_keeps_only_what_the_person_said(build):  # noqa: F811
    client = build(goal=False)
    store = client.app.state.store
    batch = set_limit(store, 1, NOW.date())
    with store._db(write=True) as db:
        changes = db.execute("SELECT changes FROM batches WHERE id=?", (batch,)).fetchone()[0]
        told = json.dumps({"kind": "saved", "transcript": "keep some money", "question": None,
                           "answer": "Done. 3000 rupees in the piggy bank by 31 December."})
        db.execute("INSERT INTO chat_turns (list_id, request_id, day, data, batch_id, changes) VALUES (1,'old',?,?,?,?)",
                   (NOW.date().isoformat(), told, batch, changes))
    [turn] = client.get("/api/chat").json()["data"]["turns"]
    assert turn["transcript"] == "keep some money" and not turn["answer"] and not turn["status"] and "goal" not in turn


def test_the_row_goes_along_with_the_list(store):
    store.sign_in(ANNA, browser(store, "chai")[0])
    token, theirs = browser(store)
    set_limit(store, theirs, DAY)
    account = store.visitor(store.sign_in(ANNA, token)).list_id
    assert account != theirs and limit_of(store, account)["saving"] == 300_000


def test_a_put_into_a_goal_and_its_undo_leave_the_row_alone(build):  # noqa: F811
    client = build()
    before = limit_of(client.app.state.store, 1)
    batch = add(client, saved=100)
    data(client.post(f"/api/batches/{batch}/undo"))
    assert limit_of(client.app.state.store, 1) == before


@pytest.mark.skipif(not shutil.which("node"), reason="Node is not installed")
def test_a_new_day_still_begins_at_midnight_in_india(tmp_path):
    from tests.test_page_parts import run
    assert run(tmp_path, "newday.js", {}, """
      report(['2026-12-26T18:00:00Z', '2026-12-25T18:30:00Z', '2026-12-27T12:00:00Z'].map((at) =>
        part.untilNext('2026-12-26', Date.parse(at)) / 60000));
    """) == [30, 1440, 5]



def test_the_model_is_never_told_of_a_limit():
    from app.goal_words import GOAL_FIRST, GOAL_RULES
    from app.instructions import INSTRUCTIONS
    from app.pot_words import POT_RULES
    for told in (GOAL_FIRST, GOAL_RULES, POT_RULES, INSTRUCTIONS):
        assert "limit" not in told.lower() and "until the" not in told.lower()
