"""A refresh keeps the page that was open, also after the first page has become habits."""
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).parent.parent
SCRIPT = """
const part = () => ({ hidden: false, contains: () => false, focus() {}, querySelectorAll: () => [], setAttribute() {}, removeAttribute() {},
  classList: { toggle() {} }, dataset: {} });
const parts = {};
globalThis.document = { getElementById: id => parts[id] ??= part(), querySelectorAll: () => [], activeElement: null };
const calls = [];
globalThis.window = { scrollY: 0, scrollTo() {}, addEventListener() {}, history: {
  state: JSON.parse(process.argv[1]), replaceState(s) { this.state = s; calls.push('replace'); }, pushState(s) { this.state = s; } } };
const v = await import(process.argv[2]);
for (const name of ['month', 'goals']) v.addView(name, { isState: s => s?.view === name, show: () => v.turnTo(name) });
v.landing(true, { ready: true });
v.restoreView();
console.log(v.view(), JSON.stringify(window.history.state));
"""


@pytest.mark.skipif(not shutil.which("node"), reason="Needs Node")
@pytest.mark.parametrize("state,shown", [
    ('{"view": "month"}', "month"), ('{"view": "goals"}', "goals"), ('{"view": "week"}', "week"),
    ('{"drawer": true}', "habits"), ("null", "habits")])
def test_a_refresh_keeps_the_page(state, shown):
    done = subprocess.run(["node", "--input-type=module", "-e", SCRIPT, "--", state, (ROOT / "app/static/views.js").as_uri()],
                          capture_output=True, text=True, timeout=20)
    assert done.stdout.split()[0:1] == [shown], done.stderr[-800:]
    if shown == "habits":
        assert done.stdout.split()[1] == "null"
