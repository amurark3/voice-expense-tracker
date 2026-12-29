"""The browser suggests a language. Only the confirmation button opens the book."""
import shutil

import pytest

from app.i18n import LANGUAGES
from tests.test_page import STATIC, words
from tests.test_page_parts import run

PICKER = {"en-IN": "Choose your language"}
pytestmark = pytest.mark.skipif(not shutil.which("node"), reason="Node is not installed")

AROUND = {
    "languages.js": (STATIC / "languages.js").read_text(encoding="utf-8"),
    "dom.js": """
      export const icon = name => name;
      export const el = (tag, attrs, ...children) => ({
        tag, attrs, children,
        addEventListener(event, f) { this[event] = f; },
        replaceChildren(...items) { this.children = items; },
      });
      export const byId = id => globalThis.page[id] ??= el('div', {});
    """,
}
START = """
  import { htmlLang, LANGUAGES } from './languages.js';
  function show(languages) {
    globalThis.page = {};
    globalThis.saved = [];
    Object.defineProperty(globalThis, 'navigator', { configurable: true, value: { languages } });
    part.prepareWelcome((code, button) => saved.push([code, button.lang]));
    const checked = page['picker-list'].children.filter(label => label.children[0].attrs.checked);
    return [page.picker.lang, page['picker-title'].textContent, [page['welcome-title'].textContent, page['welcome-save'].textContent],
      page['welcome-detail'].textContent, page['welcome-action'].textContent, page['picker-hint'].textContent,
      checked.map(label => label.children[0].attrs.value), page['confirm-label'].textContent];
  }
"""


def test_welcome_before_choosing_a_language(tmp_path):
    screens = run(tmp_path, "welcome.js", AROUND, START + """
      report(Object.fromEntries([
        ...LANGUAGES.map(({ code }) => [code, show(['de', htmlLang(code), 'en'])]),
        ['unknown', show(['de'])], ['empty', show([])], ['regional', show(['hi', 'en-US'])],
      ]));
    """)
    for code in LANGUAGES:
        language, picker, title, detail, action, hint, checked, confirm = screens[code]
        assert language == ("or-IN" if code == "od-IN" else code)
        assert picker == PICKER.get(code, picker) and picker
        assert title == [words(code)["home_title"], words(code)["home_title_save"]]  # Home opens with the same words
        assert detail and action and hint and confirm
        assert checked == [code]
    assert screens["unknown"] == screens["empty"] == screens["en-IN"]
    assert screens["regional"] == screens["hi-IN"]


def test_preview_in_every_language_and_save_only_the_last_on_confirmation(tmp_path):
    result = run(tmp_path, "welcome.js", AROUND, START + """
      show(['en']);
      const choices = page['picker-list'].children;
      const labels = choices.map(label => {
        label.children[0].change();
        return [page['confirm-language'].lang, page['confirm-label'].textContent, page['picker-title'].textContent, page['picker-hint'].textContent];
      });
      const before = saved.length;
      page['confirm-language'].click();
      report({ labels, before, saved });
    """)
    assert result["before"] == 0
    labels = {code: said[0] for code, *said in result["labels"]}
    for column in zip(*result["labels"]):  # the heading and the hint change with the button
        assert len(set(column)) == len(LANGUAGES)
    assert labels.keys() == {"or-IN" if code == "od-IN" else code for code in LANGUAGES}
    assert len(set(labels.values())) == len(LANGUAGES)
    assert labels["en-IN"] == "Continue in English"
    assert labels["hi-IN"] == "हिन्दी में आगे बढ़ें"
    assert result["saved"] == [["od-IN", "or-IN"]]


def test_welcome_shows_a_spending_choice_before_confirmation(tmp_path):
    examples = run(tmp_path, "welcome.js", AROUND, START + """
      report(LANGUAGES.map(({code}) => {
        const screen = show([htmlLang(code)]);
        return [screen[2].join(' '), screen[3], ...['ask','usual','less','keep','often'].map(k=>page['welcome-'+k]?.textContent)];
      }));
    """)
    for column in zip(*examples):
        assert all(column) and len(set(column)) >= len(LANGUAGES) - 1  # "every week" is the same in two of them
    assert "Save" in examples[2][0] and "habit" in examples[2][1]


def test_the_example_follows_the_language_that_is_looked_at(tmp_path):
    """It uses the words the book itself uses, and is there before any language file is."""
    shown = run(tmp_path, "welcome.js", AROUND, START + """
      show(['en']);
      report(Object.fromEntries(page['picker-list'].children.map(label => {
        label.children[0].change();
        return [label.children[0].attrs.value, [page['picker-example'].lang, page['picker-said'].textContent,
          ...['tea', 'auto', 'today', 'book', 'wrote'].map(part => page['picker-' + part].textContent)]];
      })));
    """)
    for code in LANGUAGES:
        language, said, *rest = shown[code]
        book = words(code)
        assert language == ("or-IN" if code == "od-IN" else code)
        assert rest == [book[key] for key in ("home_chai", "home_auto", "today", "home_book", "home_saved")]
        assert said == f"“{book['home_chai']} 40, {book['home_auto'].lower()} 120”"


def test_every_choice_says_what_it_offers(tmp_path):
    offered = run(tmp_path, "welcome.js", AROUND, START + """
      show(['en']);
      report(page['picker-list'].children.map(label => [label.children[0].attrs.value, label.children[0].attrs.type, label.children[2].children[0]]));
    """)
    assert {code: line for code, _, line in offered} == {code: words(code)["tagline"] for code in LANGUAGES}
    assert {kind for _, kind, _ in offered} == {"radio"}


def test_the_order_of_the_choices(tmp_path):
    order = run(tmp_path, "welcome.js", AROUND, START + """
      report(['en', 'hi', 'hi-Latn-IN', 'ta'].map(tag => {
        show([tag]);
        const inputs = page['picker-list'].children.map(label => label.children[0]);
        return [inputs.filter(one => one.attrs.checked).map(one => one.attrs.value), inputs.map(one => one.attrs.value)];
      }));
    """)
    usual = ["hi-IN", "hi-Latn-IN", "en-IN", "bn-IN"]
    assert [checked for checked, _ in order] == [["en-IN"], ["hi-IN"], ["hi-Latn-IN"], ["ta-IN"]]
    assert all(codes[:4] == usual for _, codes in order[:3]) and order[3][1][:4] == ["ta-IN", *usual[:3]]
    assert all(len(codes) == len(LANGUAGES) for _, codes in order)
