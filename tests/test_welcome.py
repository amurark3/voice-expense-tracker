"""The browser suggests a language. Only the confirmation button opens the book."""
import shutil

import pytest

from app.i18n import LANGUAGES
from tests.test_page import STATIC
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
    return [page.picker.lang, page['picker-title'].textContent, page['welcome-title'].textContent,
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
        assert title and detail and action and hint and confirm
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
    labels = {code: words[0] for code, *words in result["labels"]}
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
        return [screen[2], screen[3], ...['ask','usual','less','keep'].map(k=>page['welcome-'+k]?.textContent)];
      }));
    """)
    for column in zip(*examples):
        assert all(column) and len(set(column)) == len(LANGUAGES)
    assert "spend" in examples[1][1] and "keep" in examples[1][1]
