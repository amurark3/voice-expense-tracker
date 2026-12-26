"""The browser's preferred language is only a hint for the first screen."""
import shutil

import pytest

from app.i18n import LANGUAGES, strings
from tests.test_page import STATIC
from tests.test_page_parts import run

pytestmark = pytest.mark.skipif(not shutil.which("node"), reason="Node is not installed")


def test_welcome_before_choosing_a_language(tmp_path):
    around = {
        "dom.js": "export const byId = (id) => globalThis.page[id] ??= {};",
        "languages.js": (STATIC / "languages.js").read_text(encoding="utf-8"),
    }
    screens = run(tmp_path, "welcome.js", around, """
      import { htmlLang, LANGUAGES } from './languages.js';
      function show(languages) {
        globalThis.page = {};
        Object.defineProperty(globalThis, 'navigator', { configurable: true, value: { languages } });
        part.prepareWelcome();
        return [page.picker.lang, page['picker-title'].textContent, page['welcome-title'].textContent,
          page['welcome-detail'].textContent, page['welcome-action'].textContent];
      }
      report(Object.fromEntries([
        ...LANGUAGES.map(({ code }) => [code, show(['de', htmlLang(code), 'en'])]),
        ['unknown', show(['de'])], ['empty', show([])], ['regional', show(['hi', 'en-US'])],
      ]));
    """)
    for code in LANGUAGES:
        language, picker, title, detail, action = screens[code]
        assert language == ("or-IN" if code == "od-IN" else code)
        assert picker == strings(code)["picker_title"]
        assert title and detail and action
    assert screens["unknown"] == screens["empty"] == screens["en-IN"]
    assert screens["regional"] == screens["hi-IN"]
