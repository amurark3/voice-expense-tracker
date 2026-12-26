"""The one sign of waiting: it comes fast, is heard once, and always ends."""
import shutil

import pytest

from tests.test_page_parts import SOUND_AROUND, run

pytestmark = pytest.mark.skipif(not shutil.which("node"), reason="Node is not installed")

AROUND = {"dom.js": "export const icon = () => ({ ring: true, remove() { this.gone = true; } });",
          "i18n.js": "export const t = (key) => key;"}
PAGE = """
  const pause = (ms) => new Promise((resolve) => { setTimeout(resolve, ms); });
  const news = { said: [], text: '', get textContent() { return this.text; }, set textContent(text) { this.text = text; if (text) this.said.push(text); } };
  globalThis.document = { querySelector: () => news };
  const node = () => ({ has: {}, rings: [], isConnected: true, closest: () => null, prepend(ring) { this.rings.push(ring); },
    setAttribute(name, value) { this.has[name] = value; }, removeAttribute(name) { delete this.has[name]; } });
  const visible = (one) => one.rings.filter((ring) => !ring.gone).length;
"""


def loader(folder, script):
    return run(folder, "loader.js", AROUND, PAGE + script)


def test_the_ring_is_there_within_a_tenth_of_a_second_and_goes(tmp_path):
    assert loader(tmp_path, """
      const one = node();
      const end = part.waitAt(one);
      const locked = one.has['aria-disabled'];
      await pause(95);
      const during = [visible(one), one.has['aria-busy']];
      end(); end();
      report([locked, during, visible(one), one.has]);
    """) == ["true", [1, "true"], 0, {}]


def test_what_is_there_at_once_shows_no_ring_and_says_nothing(tmp_path):
    assert loader(tmp_path, """
      const one = node();
      part.waitAt(one)();
      await pause(600);
      report([one.rings.length, news.said]);
    """) == [0, []]


def test_waiting_is_said_once_and_a_second_wait_in_the_same_place_replaces_the_first(tmp_path):
    assert loader(tmp_path, """
      const one = node();
      const first = part.waitAt(one);
      await pause(90);
      const second = part.waitAt(one);
      first();
      await pause(600);
      const during = [visible(one), one.has['aria-busy'], news.said];
      second();
      report([during, visible(one), news.text]);
    """) == [[1, "true", ["mic_working"]], 0, ""]


@pytest.mark.parametrize("job", ["Promise.resolve()", "Promise.reject(new Error('no'))"])
def test_a_job_ends_its_own_sign_also_when_it_fails(tmp_path, job):
    assert loader(tmp_path, f"""
      const one = node();
      await part.during(one, {job}).catch(() => {{}});
      await pause(5);
      report(one.has);
    """) == {}


@pytest.mark.parametrize("ending", ["part.hush()", "part.quiet()", "part.offer(async () => 'other')", "await pause(80)", "globalThis.fails = true; await pause(80)"])
def test_the_wait_for_a_voice_ends_once_whatever_happens(tmp_path, ending):
    assert run(tmp_path, "sound.js", SOUND_AROUND, f"""
      globalThis.document = {{ hidden: false }};
      const pause = (ms) => new Promise((resolve) => {{ setTimeout(resolve, ms); }});
      let over = 0;
      part.say(async () => {{ await pause(30); if (globalThis.fails) throw {{ code: 'unavailable' }}; return 'voice'; }}, [], () => {{ over += 1; }});
      const before = over;
      {ending};
      const after = over;
      await pause(80);
      part.hush();
      report([before, after, over]);
    """) == [0, 1, 1]


def test_play_shows_that_it_waits(tmp_path):
    assert run(tmp_path, "sound.js", SOUND_AROUND, """
      globalThis.document = { hidden: false };
      const pause = (ms) => new Promise((resolve) => { setTimeout(resolve, ms); });
      part.say(async () => { await pause(30); return 'voice'; });
      const during = part.soundAction().map((one) => [one.busy, one.label]);
      await pause(60);
      report([during, part.soundAction().map((one) => [one.busy ?? false, one.label])]);
    """) == [[[True, "mic_working"]], [[False, "play"]]]
