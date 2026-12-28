"""The "Coming soon" page about reading payments from messages and mail."""
import re

from app.i18n import LANGUAGES
from tests.test_page import STATIC, html, words
from tests.test_page_parts import run

PARTS = ("messages", "mail", "choice", "until")


def test_the_page_says_what_is_coming_in_every_language():
    assert 'id="menu-pay"' in html() and 'data-i18n="pay_soon"' in html() and "pay-sheet" not in html()
    keys = {"pay_soon", "pay_title", "pay_intro", *(f"pay_{p}{end}" for p in PARTS for end in ("", "_text"))}
    seen = set()
    for code in LANGUAGES:
        labels = words(code)
        assert {k for k in labels if k.startswith("pay_")} == keys, code
        assert all(labels[k].strip() for k in keys)
        seen.add(labels["pay_intro"])
    assert len(seen) == len(LANGUAGES), "each language in its own words"


def test_a_bank_message_does_not_stay_in_the_address(tmp_path):
    """The shortcut of an earlier version may still be on a phone."""
    around = {"dom.js": "export const byId = () => ({}); export const el = () => ({});",
              "goalpage.js": "export const pot = () => ({});", "i18n.js": "export const t = k => k;",
              "views.js": "export const addView = () => {}, onView = () => {}, takeStep = () => {}, turnTo = () => {};"}
    cleaned = run(tmp_path, "pay.js", around, """
      const jobs = {}, log = [];
      globalThis.window = { location: { hash: '#pay=Rs%20250%20paid', pathname: '/', search: '' },
        history: { state: 7, replaceState(state, _, url) { log.push([state, url]); } },
        addEventListener: (name, job) => { jobs[name] = job; } };
      part.connectPay();
      jobs.hashchange();
      window.location.hash = '#other';
      jobs.hashchange();
      report(log);""")
    assert cleaned == [[7, "/"], [7, "/"]]


def test_the_page_offers_nothing_to_tap():
    assert not re.search(r"button|href|fetch|send\(", (STATIC / "pay.js").read_text())


def test_the_app_can_still_be_put_on_a_home_screen(make):
    client = make()
    manifest = client.get("/manifest.webmanifest")
    assert manifest.headers["content-type"].startswith("application/manifest+json")
    data = manifest.json()
    assert data["start_url"] == "/" and "share_target" not in data
    assert all(client.get(icon["src"]).is_success for icon in data["icons"])
