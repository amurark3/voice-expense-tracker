"""A refresh keeps the page that was open, and every page has its own address. The plain one is Home, for everyone."""
import re
import shutil
import subprocess
from pathlib import Path

import pytest

from app.main import PAGES

ROOT = Path(__file__).parent.parent
SCRIPT = """
const part = () => ({ hidden: false, contains: () => false, focus() {}, querySelectorAll: () => [], setAttribute() {}, removeAttribute() {},
  classList: { toggle() {} }, dataset: {} });
const parts = {};
globalThis.document = { getElementById: id => parts[id] ??= part(), querySelectorAll: () => [], activeElement: null };
globalThis.window = { location: { pathname: process.argv[3] }, scrollY: 0, scrollTo() {}, addEventListener() {}, history: {
  state: JSON.parse(process.argv[1]), replaceState(s, _, path) { this.state = s; if (path) window.location.pathname = path; }, pushState(s) { this.state = s; } } };
const v = await import(process.argv[2]);
const a = await import(process.argv[2].replace('views.js', 'address.js'));
a.connectAddresses();
for (const name of ['home', 'month', 'goals']) v.addView(name, { isState: s => s?.view === name, show: () => v.turnTo(name) });
let book = null; // a habit knows its own step only when the book is there
v.addView('habit', { isState: s => book && s?.view === 'habit', show: () => v.turnTo('habit') });
v.landing(true, { ready: true });
book = {};
const go = name => () => { v.takeStep({ view: name }); v.turnTo(name); };
a.openAsked({ home: go('home'), month: go('month'), goals: go('goals'), week: v.openWeek, habits: v.goHome });
console.log(v.view(), window.location.pathname, Boolean(window.history.state?.drawer));
"""


@pytest.mark.skipif(not shutil.which("node"), reason="Needs Node")
@pytest.mark.parametrize("state,path,shown", [
    ('{"view": "month"}', "/month", "month"), ('{"view": "goals"}', "/goals", "goals"), ('{"view": "week"}', "/week", "week"),
    ('{"view": "home"}', "/", "home"), ('{"drawer": true}', "/habits", "habits"), ("null", "/habits", "habits"),
    ('{"view": "habit", "example": true}', "/habits", "habit"), ("null", "/", "home"), ("null", "/month", "month"), ("null", "/week", "week"), ("null", "/goals", "goals")])
def test_a_refresh_or_a_link_opens_the_page(state, path, shown):
    done = subprocess.run(["node", "--input-type=module", "-e", SCRIPT, "--", state, (ROOT / "app/static/views.js").as_uri(), path],
                          capture_output=True, text=True, timeout=20)
    assert done.stdout.split() == [shown, path, "false"], done.stderr[-800:]


def test_the_server_answers_every_address_the_page_can_write(make):
    script = (ROOT / "app/static/address.js").read_text(encoding="utf-8")
    written = set(re.findall(r"\w+: '(/[\w-]*)'", script))
    assert written == set(PAGES)
    client = make()
    start = client.get("/").text
    assert all(client.get(path).text == start for path in PAGES)
    assert client.get("/nowhere").status_code == 404
