"""Home, and the commas in typed amounts. The page itself was looked at in a real browser."""
import json
import re

from app.i18n import LANGUAGES
from tests.test_page import STATIC, html, words
from tests.test_page_parts import run

AROUND = {"i18n.js": "export const language = () => 'en-IN', t = String, fill = String;", "names.js": "export const shownName = String;"}


def test_home_is_there_and_speaks_every_language():
    assert 'id="menu-home"' in html() and 'id="masthead-home"' in html() and '<section id="home"' in html()
    keys = {k for k in words() if k == "home" or k.startswith("home_")}
    script = (STATIC / "home.js").read_text()
    for name in re.findall(r"\['(\w+)', '\w+', '\w+'\]", script):
        assert f"home_{name}_text" in keys
    for code in LANGUAGES:
        labels = words(code)
        assert {k for k in labels if k == "home" or k.startswith("home_")} == keys
        assert all(labels[k].strip() for k in keys) and "{count}" in labels["home_languages"]


def test_a_shared_link_has_a_picture():
    """The size the tags promise is the size of the file, and it is small enough for WhatsApp."""
    data = (STATIC / "preview.png").read_bytes()
    assert (int.from_bytes(data[16:20], "big"), int.from_bytes(data[20:24], "big")) == (1200, 630) and len(data) < 300_000
    assert 'og:image:width" content="1200"' in html() and 'og:image:height" content="630"' in html()


def test_every_word_of_home_is_used_and_exists():
    """Words are put together from parts in a few places, so those are listed here."""
    script = "".join((STATIC / name).read_text() for name in ("home.js", "home_demo.js", "home_play.js"))
    built = {f"home_{key}_text" for key in re.findall(r"\['(\w+)', '\w+', '\w+'\]", script)}
    built |= {f"home_swap_{key}" for key in ("order", "ride", "stream")} | {"home_swaps_text", "home_pot_text", "home_swaps", "home_pot"}
    built |= {f"home_ai_{key}" for key in ("hears", "understands", "checks", "reads", "steps", "speaks")}
    used = built | set(re.findall(r"'(home_\w+)'", script)) | {f"home_{key}" for key in re.findall(r"\bwords\('(\w+)'\)", script)}
    keys = {k for k in words() if k.startswith("home_")}
    assert keys - used == {"home_auto"}  # said on the first screens, which have their own copy
    assert used - keys <= {"home_swap_", "home_ai_"}


def test_the_same_places_are_filled_in_every_language():
    keys = [k for k in words() if k.startswith("home_")]
    for code in LANGUAGES:
        for key in keys:
            assert sorted(re.findall(r"{\w+}", words(code)[key])) == sorted(re.findall(r"{\w+}", words()[key])), (code, key)


def test_nothing_is_hidden_from_someone_who_wants_no_motion():
    """Every animation leads to the plain style, so without animations the page is complete."""
    plain = "".join((STATIC / name).read_text() for name in ("home.css", "home_card.css"))
    assert "animation:" not in plain and "@keyframes" not in plain
    assert re.findall(r"([.\w-]+) {[^}]*opacity: 0;", plain) == [".home-plus"]  # floats up beside a coin, whose sum stands there anyway
    assert re.findall(r"([.\w-]+) {[^}]*visibility: hidden;", plain) == [".home-panel"] and ".home-panel.on { visibility: visible; }" in plain
    moving = (STATIC / "home_motion.css").read_text()
    before, rest = moving.split("@media (prefers-reduced-motion: no-preference) {", 1)
    after = rest[rest.index("\n}\n"):]
    assert not re.search(r"animation[\w-]*:", before.split("*/")[1] + after)
    assert "prefers-reduced-motion: reduce" in (STATIC / "home_motion.js").read_text()  # and numbers jump instead of gliding


PAGE = {
    "dom.js": """
      class Node {
        constructor(tag, attrs, children) { this.tag = tag; this.attrs = { ...attrs }; this.on = {}; this.set = {}; this.put(children);
          this.style = { setProperty: (name, value) => { this.set[name] = value; } };
          this.classList = { toggle: (name, yes) => { this.shown = yes; } }; }
        put(children) { this.children = children.flat().filter(one => one != null && one !== false); }
        append(...children) { this.put([...this.children, ...children]); }
        replaceChildren(...children) { this.put(children); }
        addEventListener(name, job) { this.on[name] = job; }
        setAttribute(name, value) { this.attrs[name] = value; }
        getAttribute(name) { return this.attrs[name]; }
        getAnimations() { return []; }
        get textContent() { return this.children.map(one => one.textContent ?? String(one)).join(''); }
        set textContent(words) { this.children = [String(words)]; }
        find(test) { return [...(test(this) ? [this] : []), ...this.children.flatMap(one => one.find?.(test) ?? [])]; }
      }
      export const el = (tag, attrs = {}, ...children) => new Node(tag, attrs, children);
      export const icon = () => null;
      export const byId = () => ({ content: { firstElementChild: { namespaceURI: 'svg' } } });
      globalThis.document = { createElementNS: (_, tag) => new Node(tag, {}, []) };
      globalThis.matchMedia = () => ({ matches: true });
    """,
    "format.js": "export const rupees = String;",
    "i18n.js": "export const t = String, fill = (key, values) => key + JSON.stringify(values);",
    "goalpage.js": """import { el } from './dom.js';
      export const action = (id, style, job, ...items) => { const node = el('button', { id, class: style }, ...items); node.on.click = () => job(node); return node; };
      export const pot = (goal, before) => el('svg', { saved: goal.saved, before });""",
}
WITH_MOTION = {**PAGE, "home_motion.js": (STATIC / "home_motion.js").read_text()}


def test_the_amounts_in_the_stories_agree(tmp_path):
    """The last line of every slip follows from the lines above it, and only one story shows at a time."""
    slips, turns = run(tmp_path, "home_demo.js", WITH_MOTION, """
      const card = part.demo();
      const panels = card.find(one => one.attrs.class === 'home-panel');
      const chips = card.find(one => one.attrs.class === 'home-chip');
      const now = () => [panels.map(one => one.shown), chips.map(one => one.attrs['aria-pressed'])];
      const turns = [now()];
      const end = n => panels[n].on.animationend({ animationName: 'home-story', target: panels[n] });
      panels[0].on.animationend({ animationName: 'home-word', target: {} }); turns.push(now());
      end(0); turns.push(now()); end(1); end(2); turns.push(now()); chips[2].on.click(); turns.push(now());
      report([panels.map(one => one.find(b => b.tag === 'b').map(b => Number(b.textContent)).filter(n => n)), turns]);""")
    (tea, swiggy, today), (week, less, kept), (left, price, after) = slips
    assert (tea + swiggy, week - less, left - price) == (today, kept, after)
    shown = [[n == at for n in range(3)] for at in (0, 0, 1, 0, 2)]
    assert turns == [[one, [str(on).lower() for on in one]] for one in shown]


def test_changes_add_up_to_what_a_year_brings(tmp_path):
    """One Swiggy less is the same amount in the story, in a year and in the pot. The line rises with the sum."""
    around = {**WITH_MOTION, "home_demo.js": (STATIC / "home_demo.js").read_text()}
    kept, years = run(tmp_path, "home_play.js", around, """
      import { KEPT } from './home_demo.js';
      const card = part.swaps();
      const [chips, seen, told, line] = [card.find(one => one.attrs.class === 'home-chip'), card.find(one => one.attrs.class === 'home-figure')[0],
        card.find(one => one.attrs.role === 'status')[0], card.find(one => one.attrs.class === 'changed')[0]];
      const now = () => [Number(seen.textContent), told.textContent, Number(line.attrs.y2)];
      const years = [now()];
      for (const n of [1, 2, 0, 1, 2]) { chips[n].on.click(); years.push(now()); }
      report([KEPT, years]);""")
    order, ride, stream = kept * 52, 120 * 52, 470 * 12
    assert order == 16_380
    sums = [order, order + ride, order + ride + stream, ride + stream, stream, 0]
    assert [year for year, _, _ in years] == sums
    assert [told for _, told, _ in years[1:]] == [f"{year} home_year" for year in sums[1:]]
    ends = {year: end for year, _, end in years}
    assert [ends[year] for year in sorted(ends, reverse=True)] == sorted(ends.values())


def test_the_pot_fills_and_starts_over(tmp_path):
    around = {**WITH_MOTION, "home_demo.js": (STATIC / "home_demo.js").read_text()}
    sums, coin = run(tmp_path, "home_play.js", around, """
      const card = part.fillingPot();
      const seen = card.find(one => one.attrs.class === 'home-figure')[0];
      const sums = [Number(seen.textContent)];
      card.find(one => one.attrs.id === 'home-drop')[0].on.click();
      const coin = card.find(one => one.tag === 'svg')[0].attrs;
      for (let n = 0; n < 101; n += 1) { sums.push(Number(seen.textContent)); card.find(one => one.attrs.id === 'home-drop')[0].on.click(); }
      report([sums, coin]);""")
    assert sums[:3] == [18_500, 18_815, 19_130] and coin == {"saved": 18_815, "before": 18_500}
    assert max(sums) == 50_000 and sums[sums.index(50_000) + 1] == 18_500


def test_commas_are_put_in_the_indian_places(tmp_path):
    typed = ["", "5", "999", "1000", "100000", "1,00,00,0", "10000000", "1234.5", "1234.", "₹ 50000", "१२३४५६", "12a", "1.2.3", ".5", 1500, 99.5]
    assert run(tmp_path, "format.js", AROUND, f"report({json.dumps(typed)}.map(part.grouped));") == [
        "", "5", "999", "1,000", "1,00,000", "1,00,000", "1,00,00,000", "1,234.5", "1,234.", "₹ 50,000", "१,२३,४५६", "12a", "1.2.3", ".5",
        "1,500", "99.5"]


def test_every_grouped_amount_is_read_back(tmp_path):
    amounts = [1, 999, 1000, 12345, 100000, 999999.99, 1000000]
    assert run(tmp_path, "format.js", AROUND, f"report({json.dumps(amounts)}.map(n => part.readAmount(part.grouped(n))));") == amounts


def test_the_caret_stays_where_the_person_types(tmp_path):
    around = {**AROUND, "format.js": (STATIC / "format.js").read_text()}
    found = run(tmp_path, "amounts.js", around, """
      const jobs = {};
      globalThis.document = { addEventListener: (name, job) => { jobs[name] = job; } };
      part.writeAmounts();
      const field = (value, at, mode = 'decimal') => ({ tagName: 'INPUT', value, selectionStart: at, selectionEnd: at,
        getAttribute: () => mode, setSelectionRange(a, b) { this.selectionStart = a; this.selectionEnd = b; } });
      const type = (...one) => { const f = field(...one); jobs.input({ target: f }); return [f.value, f.selectionStart]; };
      const skip = (value, at, inputType) => { const f = field(value, at); jobs.beforeinput({ target: f, inputType }); return f.selectionStart; };
      report([type('1000', 4), type('1,0050', 3), type('1234', 1), type('1000', 4, 'numeric'), type('chai 40', 7),
        skip('1,000', 2, 'deleteContentBackward'), skip('1,000', 1, 'deleteContentForward'), skip('1,000', 5, 'deleteContentBackward')]);""")
    assert found == [["1,000", 5], ["10,050", 2], ["1,234", 1], ["1000", 4], ["chai 40", 7], 1, 2, 5]


def test_dates_are_written_and_read_day_first(tmp_path):
    typed = ["25/12/2026", "5/1/2027", "25-12-26", "२५/१२/२०२६", "12/25/2026", "31/02/2026", "29/02/2028", "2026-12-25", "25/12", ""]
    assert run(tmp_path, "format.js", AROUND, f"report([part.writtenDate('2026-12-25'), ...{json.dumps(typed)}.map(part.readDate)]);") == [
        "25/12/2026", "2026-12-25", "2027-01-05", "2026-12-25", "2026-12-25", "", "", "2028-02-29", "", "", ""]


def test_every_language_puts_the_day_first():
    for code in LANGUAGES:
        labels = words(code)
        for key in ("date_short", "period_day"):
            assert labels[key].index("{day}") < labels[key].index("{month}"), (code, key)
        assert labels["month_year"].index("{month}") < labels["month_year"].index("{year}"), code
        assert labels["period_days"].index("{last}") < labels["period_days"].index("{month}"), code
