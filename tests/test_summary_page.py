"""How the page asks for the week and its sound, run in Node with a small stand-in for the browser."""
import json
import shutil
import subprocess

import pytest

from tests.test_page import STATIC

pytestmark = pytest.mark.skipif(not shutil.which("node"), reason="Node is not installed")

BROWSER = """
const node = () => ({ closest: () => null, content: { firstElementChild: { cloneNode: () => ({ remove() {} }) } }, append() {}, prepend() {}, addEventListener() {}, setAttribute() {}, removeAttribute() {},
  play: async () => {}, pause() {}, load() {}, classList: { add() {}, remove() {}, toggle() {} }, dataset: {},
  querySelector: () => node(), querySelectorAll: () => [], style: {} });
globalThis.document = { getElementById: node, createElement: node, querySelector: node, querySelectorAll: () => [],
  addEventListener() {}, documentElement: node(), body: node() };
globalThis.window = globalThis;
globalThis.addEventListener ??= () => {};
globalThis.matchMedia = () => ({ matches: true, addEventListener() {} });
globalThis.Audio = function Audio() { return node(); };
globalThis.URL.createObjectURL ??= () => 'blob:x';
const asked = [];
let answers = [];
const json = (status, body) => new Response(JSON.stringify(body), { status, headers: { 'Content-Type': 'application/json' } });
const text = (id) => () => json(200, { success: true, data: { id, text: `text ${id}`, story: true } });
const sound = () => new Response('mp3', { headers: { 'Content-Type': 'audio/mpeg' } });
const gone = () => json(404, { success: false, error: { code: 'not_found' } });
globalThis.fetch = async (path) => { asked.push(path); return answers.shift()(); };
const shown = [];
"""


def page(steps):
    """What was asked of the server and shown, after the steps."""
    script = (f"{BROWSER} const {{ createSummary }} = await import({json.dumps((STATIC / 'summary.js').as_uri())});"
              "const summary = createSummary({ onSummary: (week) => shown.push(week), onFailed: (code) => shown.push(code) });"
              f"{steps} console.log(JSON.stringify({{ asked, shown: shown.map((one) => one?.text ?? one) }}));")
    done = subprocess.run(["node", "--input-type=module", "--eval", script], capture_output=True, text=True, timeout=20)
    assert done.returncode == 0, done.stderr
    return json.loads(done.stdout)


def test_the_sound_is_asked_for_by_the_id_of_the_text():
    found = page("answers = [text('a1'), sound]; await summary.hear(); await shown[0].getSound(() => true);")
    assert found == {"asked": ["/api/summary", "/api/summary/audio?id=a1"], "shown": ["text a1"]}


def test_a_text_that_was_replaced_elsewhere_is_told_anew_and_only_once():
    found = page("""answers = [text('a1'), gone, text('b2'), gone]; await summary.hear();
        await shown[0].getSound(() => true).catch(() => {});
        await new Promise((resolve) => { setTimeout(resolve, 50); });
        await shown[1].getSound(() => true).catch(() => {});
        await new Promise((resolve) => { setTimeout(resolve, 50); });""")
    assert found["shown"] == ["text a1", "text b2"]
    assert found["asked"][-1] == "/api/summary/audio?id=b2" and len(found["asked"]) == 4


def test_after_a_sound_arrived_a_later_replacement_is_told_anew_too():
    found = page("""answers = [text('a1'), gone, text('b2'), sound, gone, text('c3')]; await summary.hear();
        await shown[0].getSound(() => true).catch(() => {});
        await new Promise((resolve) => { setTimeout(resolve, 50); });
        await shown[1].getSound(() => true);
        await shown[1].getSound(() => true).catch(() => {});
        await new Promise((resolve) => { setTimeout(resolve, 50); });""")
    assert found["shown"] == ["text a1", "text b2", "text c3"]


def test_play_works_again_after_two_replacements_in_a_row():
    found = page("""const settle = () => new Promise((resolve) => { setTimeout(resolve, 50); });
        answers = [text('a1'), gone, text('b2'), gone, gone, text('c3')]; await summary.hear();
        await shown[0].getSound(() => true).catch(() => {}); await settle();
        await shown[1].getSound(() => true).catch(() => {}); await settle();
        await shown[1].getSound(() => true).catch(() => {}); await settle();""")
    assert found["shown"] == ["text a1", "text b2", "text c3"]


def test_a_second_tap_while_it_is_coming_asks_nothing():
    found = page("""answers = [text('a1'), text('b2')]; const first = summary.hear(); summary.hear(); await first; summary.hear();""")
    assert found == {"asked": ["/api/summary"], "shown": ["text a1"]}


def test_after_it_was_dropped_it_can_be_asked_for_again():
    found = page("""answers = [text('a1'), text('b2')]; const first = summary.hear(); summary.drop(); await first; await summary.hear();""")
    assert found == {"asked": ["/api/summary"] * 2, "shown": ["text b2"]}
