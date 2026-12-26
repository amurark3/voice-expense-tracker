"""How the page shows names in its language: in place, once asked for, without losing what the user is doing."""
import json
import re
import shutil

import pytest

from tests.test_page import STATIC
from tests.test_page_parts import ENTRY_AROUND, run

pytestmark = pytest.mark.skipif(not shutil.which("node"), reason="Node is not installed")

NAMES_AROUND = {
    "i18n.js": "export let language = () => globalThis.code;",
    "api.js": "export const translateNames = (names) => { sent.push(names); return answer(names); };",
}
PAGE = """
  const realTimeout = globalThis.setTimeout;
  // A long rest must not keep Node from ending.
  globalThis.setTimeout = (job, ms) => { const timer = realTimeout(job, ms); if (ms > 1000) timer.unref(); return timer; };
  globalThis.sent = [];
  globalThis.code = 'en-IN';
  const pause = (ms = 5) => new Promise((resolve) => { setTimeout(resolve, ms); });
  const region = { live: 'polite', seen: [], getAttribute() { return this.live; },
    setAttribute(_, value) { this.live = value; this.seen.push(value); } };
  const node = (name) => ({ dataset: { name }, text: name, writes: 0, closest: () => region,
    get textContent() { return this.text; }, set textContent(value) { this.text = value; this.writes += 1; } });
  let nodes = ['rashan', 'chai', 'rashan', '40'].map(node);
  globalThis.document = { querySelectorAll: () => nodes };
  globalThis.answer = async (names) => ({ language: 'en-IN', shown: { rashan: 'Groceries', chai: 'chai' } });
"""


def names(folder, script):
    return run(folder, "names.js", NAMES_AROUND, PAGE + script)


def test_all_missing_names_go_in_one_request_and_change_in_place(tmp_path):
    assert names(tmp_path, """
      let told = 0;
      part.onNames(() => { told += 1; });
      part.askForNames(); part.askForNames();
      await pause();
      part.askForNames();
      await pause();
      report([sent, nodes.map((one) => [one.text, one.writes]), told]);
    """) == [[["rashan", "chai"]], [["Groceries", 1], ["chai", 0], ["Groceries", 1], ["40", 0]], 1]


def test_a_changed_name_is_not_read_out_again(tmp_path):
    assert names(tmp_path, """
      part.askForNames();
      await pause();
      const during = region.seen[0];
      await pause(400);
      report([during, region.live]);
    """) == ["off", "polite"]


def test_a_failure_leaves_the_names_and_is_not_repeated_at_once(tmp_path):
    assert names(tmp_path, """
      globalThis.answer = async () => { throw { code: 'unavailable' }; };
      for (let n = 0; n < 3; n += 1) { part.askForNames(); await pause(); }
      report([sent.length, nodes[0].text]);
    """) == [1, "rashan"]


def test_a_name_without_an_answer_is_asked_about_once(tmp_path):
    assert names(tmp_path, """
      globalThis.answer = async () => ({ language: 'en-IN', shown: {} });
      for (let n = 0; n < 3; n += 1) { part.askForNames(); await pause(); }
      report(sent.length);
    """) == 1


def test_many_names_go_in_several_requests_and_it_ends(tmp_path):
    assert names(tmp_path, """
      nodes = Array.from({ length: 90 }, (_, n) => node(`name ${n}`));
      globalThis.answer = async () => ({ language: 'en-IN', shown: {} });
      part.askForNames();
      await pause(50);
      report(sent.map((one) => one.length));
    """) == [40, 40, 10]


def test_names_of_another_language_never_mix(tmp_path):
    assert names(tmp_path, """
      globalThis.answer = async () => { globalThis.code = 'hi-IN'; return { language: 'en-IN', shown: { rashan: 'Groceries' } }; };
      part.askForNames();
      await pause();
      const hindi = part.shownName('rashan');
      globalThis.code = 'en-IN';
      report([hindi, nodes[0].text, part.shownName('rashan')]);
    """) == ["rashan", "rashan", "Groceries"]


def saved_from_form(folder, changes):
    around = {**ENTRY_AROUND,
              "names.js": "export const shownName = (name) => (name === 'rashan' ? 'Groceries' : name), askForNames = () => {}, chooseName = (name) => { globalThis.chosen = name; };",
              "api.js": """export const addEntry = null, deleteEntry = null;
                export const editEntry = async (id, fields) => { globalThis.fields = fields; return {}; };"""}
    return run(folder, "entry.js", around, f"""
      const {{ byId }} = await import('./dom.js');
      const entry = {{ id: 1, item: 'rashan', amount: 40, category: 'groceries', date: '2026-12-25' }};
      part.createEntrySheet({{ onDone() {{}}, onFailed() {{}} }}).open(entry, {{ today: '2026-12-25', customs: [] }});
      const shown = byId('entry-item').value;
      Object.entries({json.dumps(changes)}).forEach(([name, value]) => {{ byId(`entry-${{name}}`).value = value; }});
      byId('entry-form').on.submit({{ preventDefault() {{}} }});
      await new Promise((resolve) => {{ setTimeout(resolve, 5); }});
      report([shown, globalThis.fields ?? null, globalThis.chosen ?? null]);
    """)


@pytest.mark.parametrize("changes,sent", [
    ({}, None), ({"amount": "50"}, {"amount": 50}), ({"item": "Vegetables"}, {"item": "Vegetables"}),
    ({"item": " Groceries ", "amount": "50"}, {"amount": 50})])
def test_the_form_shows_the_page_s_word_and_sends_only_what_was_typed(tmp_path, changes, sent):
    assert saved_from_form(tmp_path, changes) == ["Groceries", sent, (sent or {}).get("item")]


@pytest.mark.parametrize("newest,other,example", [("auto", "milk", True), ("rashan", "milk", False), ("Groceries", "rashan", False)])
def test_the_example_uses_only_a_name_that_voice_knows_too(tmp_path, newest, other, example):
    around = {"dom.js": "const hint = {}; export const byId = () => hint;",
              "i18n.js": "export const t = (key) => key, fill = (key, values) => `${key} ${values.item}`;",
              "memory.js": "export const recall = () => null, remember = () => {};",
              "names.js": "export const shownName = (name) => (name === 'rashan' ? 'Groceries' : name);"}
    text = run(tmp_path, "lessons.js", around, f"""
      const {{ byId }} = await import('./dom.js');
      const entry = (id, item) => ({{ id, item, amount: 40, date: 'today' }});
      part.teachFrom([entry(2, '{newest}'), entry(1, '{other}')], 'today');
      report(byId('hint').textContent);
    """)
    assert (f"try_change {newest}" in text) == example and ("try_ask" in text) != example


def test_two_names_shown_alike_on_one_line_keep_the_words_that_were_said(tmp_path):
    assert names(tmp_path, """
      nodes[0].dataset.unlike = 'kirana';
      globalThis.answer = async () => ({ language: 'en-IN', shown: { rashan: 'Groceries', kirana: 'Groceries' } });
      nodes.push(node('kirana'));
      nodes[4].dataset.unlike = 'rashan';
      part.askForNames();
      await pause();
      report([nodes[0].text, nodes[4].text, nodes[2].text, part.shownBeside('rashan', 'milk')]);
    """) == ["rashan", "kirana", "Groceries", "Groceries"]


def test_a_name_the_person_typed_is_shown_at_once_and_not_asked_about(tmp_path):
    assert names(tmp_path, """
      part.learnNames({ language: 'en-IN', shown: { rashan: 'Groceries', chai: 'Tea' } });
      part.chooseName('rashan');
      part.askForNames();
      await pause();
      report([part.shownName('rashan'), nodes[0].text, nodes[1].text, sent.length]);
    """) == ["rashan", "rashan", "Tea", 0]


def test_another_language_is_asked_for_right_after_a_failure(tmp_path):
    assert names(tmp_path, """
      globalThis.answer = async () => {
        if (sent.length > 1) return { language: 'hi-IN', shown: { rashan: 'राशन' } };
        globalThis.code = 'hi-IN';
        throw { code: 'unavailable' };
      };
      part.askForNames();
      await pause();
      report([sent.length, nodes[0].text]);
    """) == [2, "राशन"]


def test_a_failed_request_is_tried_once_more_by_itself(tmp_path):
    assert names(tmp_path, """
      const timers = [];
      const wait = globalThis.setTimeout;
      globalThis.setTimeout = (job, ms) => (ms > 1000 ? timers.push(job) : wait(job, ms));
      let now = 0;
      globalThis.performance = { now: () => now };
      globalThis.answer = async () => { throw { code: 'unavailable' }; };
      part.askForNames();
      await pause();
      now += 61000;
      timers[0]();
      await pause();
      report([sent.length, timers.length]);
    """) == [2, 1]


def test_names_are_only_drawn_as_nodes_that_can_change_in_place():
    """A name written any other way would stay in the other language until the page is drawn anew."""
    for path in STATIC.glob("*.js"):
        text = path.read_text(encoding="utf-8")
        assert path.name in ("format.js", "labels.js") or "categoryName" not in text, path.name
        assert not re.search(r"el\([^)\n]*\.item\b", text), path.name
