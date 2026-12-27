"""The parts behind "Add it?". The sheets themselves are driven in a real browser by pay_browser.mjs."""
import json
import re
from hashlib import sha256

from app.i18n import LANGUAGES
from app.shop_words import RULES
from tests.test_page import STATIC, html, words
from tests.test_page_parts import run

AROUND = {
    "api.js": "export const send = async () => ({});",
    "format.js": "export const CATEGORIES = ['other', 'chai_snacks', 'groceries'];",
    "memory.js": """const kept = {};
      globalThis.kept = kept;
      export const recall = name => kept[name] ?? null;
      export const remember = (name, value) => { kept[name] = value; };""",
}
BOOK = dict(entries=[], income=[], saved=[], gone=[], refunds=[], back=[], cards=[], learned={"corner shop": "groceries"}, shops=RULES)


def spent(item, amount, date="2026-12-27", **more):
    return dict(flow="expense", item=item, amount=amount, date=date, reference="", **more)


def came(item, amount, date="2026-12-27", **more):
    return {**spent(item, amount, date), "flow": "income", **more}


def judge(folder, code, **more):
    return run(folder, "paybook.js", AROUND, f"const book = {json.dumps({**BOOK, **more})}; report(await (async () => {code})());")


def test_the_page_has_a_place_for_payments_and_words_in_every_language():
    assert 'id="menu-pay"' in html() and 'id="pay-sheet"' in html()
    assert html().index("paylink.js") < html().index('rel="stylesheet"'), "the address is cleaned before anything else runs"
    keys = [k for k in words() if k.startswith("pay_")]
    scripts = "".join(path.read_text() for path in STATIC.glob("pay*.js"))
    used = set(re.findall(r"'(pay_\w+)'", scripts)) | {f"pay_{k}" for k in re.findall(r"(?:step|part)\('(\w+)'", scripts)}
    assert used - {"pay_"} == set(keys)
    for code in LANGUAGES:
        labels = words(code)
        assert {k for k in labels if k.startswith("pay_")} == set(keys)
        for key in keys:
            assert labels[key].strip()
            assert set(re.findall(r"\{\w+\}", labels[key])) == set(re.findall(r"\{\w+\}", words()[key])), (code, key)


def test_the_mark_is_the_one_the_server_makes_for_a_statement(tmp_path):
    one, other, back, second = judge(tmp_path, """[await part.mark({...a, reference: '612345678901'}), await part.mark(a),
      await part.mark({...a, flow: 'income'}), await part.mark(a, 1)]""".replace("[", "{ const a = " + json.dumps(
        spent("Chaayos", 25000)) + "; return [", 1) + "; }")
    assert one == "pay:" + sha256(b"25000|2026-12-27|612345678901").hexdigest()[:60]
    assert len({one, other, back, second}) == 4


def test_what_is_in_the_book_already(tmp_path):
    entries = [dict(id=1, item="Chaayos", amount=25000, date="2026-12-26", source=None),
               dict(id=2, item="My lunch", amount=9000, date="2026-12-27", source="pay:x")]
    asked = [spent("CHAAYOS PVT", 25000), spent("Chaayos", 25100), spent("Metro", 25000), spent("Chaayos", 25000, "2026-12-29"),
             spent("Dosa Hut", 9000), {**spent("Dosa Hut", 9000), "reference": "612345678901"}, came("Acme", 100), came("Acme", 200)]
    found = judge(tmp_path, f"Promise.all({json.dumps(asked)}.map(d => part.standing(d, book)))", entries=entries,
                  income=[dict(item="acme", amount=100, date="2026-12-27", kind="other", source=None)])
    assert found == ["near", None, None, None, "near", None, "near", None]
    back = [dict(item="Chaayos", amount=25000, date="2026-12-27")]
    assert judge(tmp_path, f"part.standing({json.dumps(asked[0])}, book)", back=back) == "near", "a refund made it smaller"


def test_kinds_of_income(tmp_path):
    income = [dict(item="Acme Ltd", amount=4500000, date="2026-11-28", kind="other"),
              dict(item="Ravi Stores", amount=90000, date="2026-12-01", kind="business"),
              dict(item="Ramesh", amount=50000, date="2026-11-20", kind="other")]
    asked = [came("ACME LTD", 4700000), came("Acme Ltd", 900000), came("Ravi Stores", 100), came("Ramesh", 50000),
             came("Suresh", 50000), came("Blue Solutions", 50000), came("X", 100, kind="gift")]
    found = judge(tmp_path, f"{json.dumps(asked)}.map(d => part.kindOf(d, book))", income=income)
    assert [f["kind"] for f in found] == ["salary", "other", "business", "other", "other", "other", "gift"]
    assert [f["sure"] for f in found] == [True, True, True, True, False, True, True]


def test_a_refund_finds_its_expense(tmp_path):
    entries = [dict(id=1, item="Myntra", amount=90000, date="2026-12-01"), dict(id=2, item="Myntra", amount=49900, date="2026-11-20"),
               dict(id=3, item="Tea", amount=49900, date="2026-12-20"), dict(id=4, item="Myntra", amount=100, date="2026-12-25")]
    known, stranger, too_much = judge(tmp_path, """[d, {...d, item: 'Zed'}, {...d, amount: 9000000}]
      .map(one => part.refundable(one, book)).map(r => [r.fit?.id ?? null, r.others.length])""".replace(
        "[d,", "{ const d = " + json.dumps(came("MYNTRA", 49900)) + "; return [d,", 1) + "; }", entries=entries)
    assert (known, stranger, too_much) == ([2, 3], [None, 3], [None, 0])


def test_money_that_only_moved(tmp_path):
    rows = [spent("A", 500), came("B", 500, "2026-12-26"), spent("C", 500), spent("D", 700), came("E", 700, "2026-12-20")]
    assert judge(tmp_path, f"[...part.swaps({json.dumps(rows)})].sort()") == [0, 1]


def test_guesses_use_choices_first_and_never_code_from_a_name(tmp_path):
    names = ["Corner Shop", "Chaayos", "Nobody", "constructor", "(.*)["]
    assert judge(tmp_path, f"{json.dumps(names)}.map(n => part.guess(n, book))") == ["groceries", "chai_snacks", "other", "other", "other"]


def test_the_phone_learns_without_keeping_the_name(tmp_path):
    report = run(tmp_path, "paymemory.js", {**AROUND, "paybook.js": (STATIC / "paybook.js").read_text()}, """
      const chosen = { item: 'Lunch', category: 'chai_snacks' };
      const usual = [];
      for (let i = 0; i < 3; i++) { await part.learn('SECRET CAFE', chosen); usual.push((await part.lookUp('secret cafe')).usual); }
      await part.learn('Secret Cafe', { ...chosen, category: 'other' });
      const changed = await part.lookUp('Secret Cafe');
      const no = [];
      for (let i = 0; i < 4; i++) no.push(await part.refuse('Spam'));
      await part.leaveOut('Spam');
      const out = [(await part.lookUp('spam')).out, part.leftOut()];
      part.askAgain();
      kept.broken = 1;
      report([usual, changed, no, out, part.leftOut(), await part.refuse(''), JSON.stringify(kept)]);""")
    usual, changed, no, out, left, empty, kept = report
    assert usual == [False, False, True] and changed == {"item": "Lunch", "category": "other", "usual": False}
    assert no == [False, False, True, False] and out == [True, 1] and left == 0 and empty is False
    assert "secret" not in kept.lower() and "spam" not in kept.lower()


def test_the_link_leaves_the_address_at_once(tmp_path):
    links = ["#pay=" + s for s in ("Rs%2020%20paid%20to%20Tea", "Rs 20 paid to 100% Tea", "%zz", "hello", "x" * 50000)]
    found = run(tmp_path, "paymessage.js", {name: (STATIC / name).read_text() for name in ("paylink.js", "payadvice.js", "paypromo.js")}, f"""
      const log = [], events = {{}};
      globalThis.location = {{ hash: '#paid', pathname: '/', search: '' }};
      globalThis.history = {{ state: 7, replaceState(state, _, url) {{ log.push(state + url); location.hash = ''; }} }};
      globalThis.window = {{ addEventListener: (name, job) => {{ events[name] = job; }} }};
      await import('./paylink.js');
      const offered = [];
      window.payLinks(found => offered.push(found));
      await new Promise(resolve => setTimeout(resolve, 5));
      for (const hash of [...{json.dumps(links)}, '#after-you-pay', '#other']) {{
        location.hash = hash;
        events.hashchange();
        if (hash !== '#other' && location.hash) throw new Error(hash);
        await new Promise(resolve => setTimeout(resolve, 5));
      }}
      report([offered, new Set(log).size, log.length]);""")
    offered, kinds, count = found
    assert [list(o) for o in offered] == [["manual"], ["drafts", "left"], ["drafts", "left"], ["guide"]]
    assert [o["drafts"][0]["amount"] for o in offered[1:3]] == [2000, 2000] and (kinds, count) == (1, 7)


def test_files_for_phones(make):
    client = make()
    shortcut = client.get("/static/bahi-khata-payments.shortcut")
    assert shortcut.content[:4] == b"AEA1" and shortcut.headers["content-type"] == "application/octet-stream"
    assert "Bahi%20Khata%20Payments.shortcut" in shortcut.headers["content-disposition"] or (
        'filename="Bahi Khata Payments.shortcut"' in shortcut.headers["content-disposition"])
    manifest = client.get("/manifest.webmanifest")
    assert manifest.headers["content-type"].startswith("application/manifest+json")
    data = manifest.json()
    assert data["share_target"]["method"] == "POST" and data["start_url"] == "/"
    assert all(client.get(icon["src"]).is_success for icon in data["icons"])
    worker = client.get("/sw.js")
    assert "javascript" in worker.headers["content-type"] and "caches" not in worker.text
    shared = client.post("/shared", data={"text": "Rs 5 paid"}, follow_redirects=False)
    assert (shared.status_code, shared.headers["location"]) == (303, "/")
    policy = client.get("/").headers["content-security-policy"]
    assert "manifest-src 'self'" in policy and "unsafe" not in policy and "default-src 'none'" in policy
