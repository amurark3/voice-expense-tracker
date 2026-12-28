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


def test_nothing_is_hidden_from_someone_who_wants_no_motion():
    """Every animation leads to the plain style, so without animations the page is complete."""
    plain, moving = (STATIC / "home.css").read_text(), (STATIC / "home_motion.css").read_text()
    assert "animation:" not in plain and "@keyframes" not in plain
    assert plain.count("opacity: 0;") == 1  # the ring around the mic, which is only there while it moves
    before, rest = moving.split("@media (prefers-reduced-motion: no-preference) {", 1)
    assert "animation" not in before.split("*/")[1] and rest.count("@media (prefers-reduced-motion: no-preference)") == 1


def test_the_sentence_at_the_top_uses_the_words_of_each_language():
    script = (STATIC / "home_pictures.js").read_text()
    said = re.findall(r"'(\w\w(?:-Latn)?-IN)': \['([^']+)', '([^']+)'\]", script)
    assert {code: names for code, *names in said} == {code: [words(code)["home_chai"], words(code)["home_auto"]] for code in LANGUAGES}


def test_the_amounts_in_the_pictures_agree():
    """What is skipped in four weeks and a bit is the month's part for the goal, and the piles end at the year."""
    script = (STATIC / "home_pictures.js").read_text()
    kept = int(re.search(r"KEPT = (\d+)", script)[1])
    goal = int(re.search(r"'home_trip', (\d+)", script)[1])
    assert abs(kept * 52 / 12 - goal) < 20 and "FOUR_WEEKS = 13" in script and "KEPT * 52" in script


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
