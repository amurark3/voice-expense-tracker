"""The savings on the page: what its sheet works out before saving, what the sign says, and when a coin falls."""
import json
import re
import shutil
import subprocess
from datetime import date

import pytest

from app import gullak
from app.i18n import LANGUAGES, placeholders, strings
from tests.test_page import STATIC, script_text
from tests.test_page_parts import FORMAT, WORDS, run

pytestmark = pytest.mark.skipif(not shutil.which("node"), reason="Node is not installed")
TODAY = date(2026, 12, 26)


def js(name, expression):
    script = (f"const part = await import({json.dumps((STATIC / name).as_uri())});"
              f"console.log(JSON.stringify({expression}));")
    done = subprocess.run(["node", "--input-type=module", "--eval", script], capture_output=True, text=True, timeout=20)
    assert done.returncode == 0, done.stderr
    return json.loads(done.stdout)


def test_the_example_of_the_demo():
    assert js("sums.js", "part.goalPlan({ money: 6000, saving: 3000, until: '2026-12-31', today: '2026-12-26' })") == {
        "spend": 3000, "daily": 500}


def test_the_sheet_works_it_out_as_the_server_does():
    cases = [(money, saving, first, before, now) for money in (900, 6000, 12345.67, 100) for saving in (50, 3000, 99.5)
             for first in (1, 14, 25, 26) for before in (0, 310.25, 2500) for now in (0, 140, 999.99)]
    asked = [dict(money=m, saving=s, until="2026-12-31", today="2026-12-26", before=b if f < 26 else 0, spentToday=n)
             for m, s, f, b, n in cases]
    for case, found in zip(cases, js("sums.js", f"{json.dumps(asked)}.map(part.goalPlan)")):
        money, saving, first, before, now = case
        goal = gullak.Goal(date(2026, 12, first), date(2026, 12, 31), round(money * 100), round(saving * 100))
        days = {TODAY: round(now * 100), **({date(2026, 12, first): round(before * 100)} if first < 26 else {})}
        share = gullak.standing(goal, days, TODAY).share if gullak.is_possible(goal, days, TODAY) else 0
        assert found["daily"] * 100 == share, case


SHEET_AROUND = {
    "api.js": """export const setGoal = async (goal, id) => { sent.push(goal); if (globalThis.fails) throw { code: fails }; return { batch_id: 7, changes: [] }; };
      export const removeGoal = async () => ({ batch_id: 8, changes: [] });""",
    "dom.js": """const fields = {};
      export const byId = (id) => (fields[id] ??= { value: '', textContent: '', on: {}, setAttribute(name, value) { this[name] = value; }, focus() { globalThis.focused = id; },
        addEventListener(name, job) { this.on[name] = job; } });
      export const newId = () => 'id';""",
    "format.js": "export const dateName = (day) => day, readAmount = (text) => Number(text) || null, rupees = (amount) => `₹${amount}`;",
    "i18n.js": "export const t = (key) => key; export const fill = (key, gaps) => `${key} ${JSON.stringify(gaps)}`;",
    "loader.js": "export const during = (node, job) => job;",
    "sheets.js": """import { byId } from './dom.js';
      export const closeSheet = (id) => { byId(id).open = false; }, openSheet = (id) => { byId(id).open = true; };""",
}
SHEET = """
  const { byId } = await import('./dom.js');
  globalThis.sent = [];
  const done = [];
  const failures = [];
  const settle = () => new Promise((resolve) => { setTimeout(resolve, 5); });
  const sheet = part.createGoalSheet({ onDone: (result, words) => done.push(words()), onFailed: (code) => failures.push(code) });
  const nothing = { goal: null, again: null, until: '2026-12-31' };
  const running = { ...nothing, goal: { saving: 3000, money: 6000, last: '2026-12-31', over: false, spent: 640, today: { spent: 140 } } };
  const type = (name, value) => { byId(`goal-${name}`).value = value; byId('goal-form').on.input(); };
  const submit = async () => { byId('goal-form').on.submit({ preventDefault() {} }); await settle(); };
"""


def sheet(folder, script):
    shutil.copy(STATIC / "sums.js", folder / "sums.js")
    return run(folder, "goalsheet.js", SHEET_AROUND, SHEET + script)


def test_a_first_goal_shows_what_it_leaves_before_it_is_saved(tmp_path):
    preview, sent, said, is_open = sheet(tmp_path, """
      sheet.open(nothing, '2026-12-26');
      type('money', '6000'); type('saving', '3000');
      const shown = byId('goal-preview').textContent;
      await submit();
      report([shown, sent, done[0], byId('goal-sheet').open]);
    """)
    assert '"spend":"₹3000","daily":"₹500"' in preview and sent == [{"saving": 3000, "money": 6000, "fresh": True}]
    assert '"daily":"500"' in said and not is_open


@pytest.mark.parametrize("money,saving,complaint,focused", [
    ("", "3000", "savings_check", "goal-money"), ("6000", "", "savings_check", "goal-saving"),
    ("3000", "3000", "err_goal_too_big", "goal-saving"), ("3000", "2999", "err_goal_too_big", "goal-saving")])
def test_amounts_that_make_no_goal_are_not_sent(tmp_path, money, saving, complaint, focused):
    assert sheet(tmp_path, f"""
      sheet.open(nothing, '2026-12-26');
      type('money', '{money}'); type('saving', '{saving}');
      await submit();
      report([sent.length, byId('goal-error').textContent, focused]);
    """) == [0, complaint, focused]


def test_changing_the_goal_keeps_the_money_and_a_fresh_start_asks_for_it(tmp_path):
    changing, fresh, sent = sheet(tmp_path, """
      sheet.open(running, '2026-12-26');
      const changing = [byId('goal-money-row').hidden, byId('goal-save').textContent, byId('goal-saving').value];
      type('saving', '2000');
      changing.push(byId('goal-preview').textContent);
      await submit();
      sheet.open(running, '2026-12-26');
      byId('goal-only').checked = false; byId('goal-fresh').checked = true; byId('goal-fresh').on.change();
      const fresh = [byId('goal-money-row').hidden, byId('goal-save').textContent, byId('goal-money').value];
      type('money', '9000');
      await submit();
      report([changing, fresh, sent]);
    """)
    # 6,000 - 2,000 - 500 of the days before, over six days.
    assert changing[:3] == [True, "save", "3000"] and '"spend":"₹3500","daily":"₹583"' in changing[3]
    assert fresh == [False, "savings_again", ""]
    assert sent == [{"saving": 2000, "money": 6000, "fresh": False}, {"saving": 3000, "money": 9000, "fresh": True}]


def test_a_goal_that_ended_starts_again_with_its_numbers(tmp_path):
    assert sheet(tmp_path, """
      sheet.open({ goal: { over: true }, again: { saving: 3000, money: 6000 }, until: '2027-01-31' }, '2027-01-01');
      report([byId('goal-title').textContent, byId('goal-kinds').hidden, byId('goal-money').value, byId('goal-saving').value]);
    """) == ["savings_again", True, "6000", "3000"]


def test_a_failure_keeps_the_sheet_open_and_two_taps_send_once(tmp_path):
    assert sheet(tmp_path, """
      sheet.open(nothing, '2026-12-26');
      type('money', '6000'); type('saving', '3000');
      globalThis.fails = 'unavailable';
      submit(); await submit();
      report([sent.length, byId('goal-sheet').open, byId('goal-error').textContent, failures, byId('goal-money').value]);
    """) == [1, True, "savings_failed", ["unavailable"], "6000"]


PAGE_AROUND = {"dom.js": "export const byId = null, el = null;", "format.js": FORMAT + "export const dateName = String;",
               "i18n.js": WORDS, "pot.js": "export const drawPot = null, sinceLastLook = null;"}


@pytest.mark.parametrize("savings,state,amount,label", [
    ({"goal": None, "note": None}, "none", None, "savings_offer"),
    ({"goal": {"over": True}, "note": None}, "over", None, "savings_ended"),
    ({"goal": {}, "note": {"text": "goal_slip_left", "amounts": {"amount": 360}}}, "running", 360, "savings_left"),
    ({"goal": {}, "note": {"text": "goal_slip_over", "amounts": {"amount": 80, "daily": 5}}}, "running", 80, "savings_over"),
    ({"goal": {}, "note": {"text": "goal_slip_used_up", "amounts": {"amount": 1860}}}, "running", 1860, "savings_safe"),
    ({"goal": {}, "note": {"text": "goal_slip_all_gone", "amounts": {}}}, "running", None, "savings_gone")])
def test_the_sign_says_one_thing(tmp_path, savings, state, amount, label):
    assert run(tmp_path, "savingspage.js", PAGE_AROUND, f"report(part.inShort({json.dumps(savings)}));") == {
        "state": state, "amount": amount, "label": label}


def looks(folder, script):
    around = {"dom.js": "export const byId = null;", "memory.js": """let kept = null;
      export const recall = () => kept, remember = (name, value) => { kept = value; };"""}
    return run(folder, "pot.js", around, """
      const look = (kept, part_, first = 'a') => part.sinceLastLook({ first, part: part_, days: kept.map((one) => ({ kept: one })) });
    """ + script)


def test_a_coin_falls_once_for_each_day_that_ended_within_its_share(tmp_path):
    assert looks(tmp_path, """
      report([look([], 0), look([true], 0.2), look([true], 0.2), look([true, false], 0.4), look([true, false, true, true, true, true], 1), look([true], 0.1, 'b')]);
    """) == [None, {"from": 0, "coins": 1}, None, None, {"from": 0.4, "coins": 3}, None]


@pytest.mark.parametrize("moment,hours", [
    ("2026-12-26T18:00:00Z", 0.5), ("2026-12-25T18:30:00Z", 24), ("2026-12-20T00:00:00Z", 24), ("2026-12-27T12:00:00Z", 1 / 12)])
def test_a_new_day_begins_at_midnight_in_india(moment, hours):
    assert js("newday.js", f"part.untilNext('2026-12-26', Date.parse('{moment}'))") == hours * 60 * 60 * 1000


def test_an_expense_saved_beside_a_question_stays_in_sight(tmp_path):
    around = {"slip.js": "export const currentSlip = () => null;", "sound.js": "export const soundAction = () => [];"}
    assert run(tmp_path, "slips.js", around, """
      const saved = part.changeSlip({ changes: [{ after: 1 }], goal_note: { text: 'x' } }, { onEdit: 1, onUndo: 1 });
      const asked = part.questionSlip('How much?', null, [], null, saved);
      const plain = part.questionSlip('How much?', null, [], null);
      report([asked.changes, asked.left, asked.text, asked.actions().map((one) => one.key), plain.changes ?? null, plain.actions().map((one) => one.key)]);
    """) == [[{"after": 1}], {"text": "x"}, "How much?", ["undo", "cancel"], None, ["cancel"]]


@pytest.mark.parametrize("code", LANGUAGES)
def test_the_words_of_the_savings(code):
    words, english = strings(code), strings("en-IN")
    ours = [key for key in english if key.startswith("savings_")]
    assert ours and all(sorted(placeholders(words[key])) == sorted(placeholders(english[key])) for key in ours)
    assert len(words["savings_menu"]) <= 11
    for key in ("savings_left", "savings_over", "savings_safe", "savings_gone", "savings_offer", "savings_change", "savings_remove"):
        assert len(words[key]) <= 24, key


def test_every_word_of_the_savings_is_used():
    text = script_text() + (STATIC / "index.html").read_text(encoding="utf-8")
    unused = [key for key in strings("en-IN") if key.startswith("savings_") and not re.search(rf"\b{key}\b", text)]
    assert unused == []


def test_dated_goals_offer_a_default_but_never_change_a_live_limit(tmp_path):
    assert sheet(tmp_path, """
      sheet.open({...nothing, suggested: 1250}, '2026-12-26');
      const a=byId('goal-saving').value;
      sheet.open({...running, suggested: 1250}, '2026-12-26');
      report([a,byId('goal-saving').value,sent]);
    """) == ['1250', '3000', []]
