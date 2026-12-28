"""The chat view with a small DOM, including late reads and a cancelled clear."""
import re
import shutil

import pytest

from app.i18n import LANGUAGES, LATIN_LETTERS, strings
from tests.test_page import STATIC, html
from tests.test_page_parts import run


def test_chat_is_a_view_with_its_own_language():
    assert 'id="menu-chat"' in html() and 'id="chat"' in html()
    for code in LANGUAGES:
        words = strings(code)
        keys = {key for key in words if key.startswith("chat_")}
        assert keys == {key for key in strings("en-IN") if key.startswith("chat_")}
        assert len({words[f"chat_{name}"] for name in ("add", "correct", "where", "save", "buy")}) == 5
        if code not in LATIN_LETTERS:
            assert not any(re.search("[a-zA-Z]", words[key]) for key in keys)


@pytest.mark.skipif(not shutil.which("node"), reason="Node is not installed")
def test_conversation(tmp_path):
    files = {name: (STATIC / name).read_text() for name in ("chatpage.js", "chatvoice.js", "sound.js", "dom.js", "labels.js", "habit_charts.js", "languages.js", "sums.js")}
    files.update({
        "api.js": """export const send = (...args) => globalThis.request(...args);
                     export const undoBatch = async id => undos.push(id);""",
        "views.js": """export const addView = (_, v) => globalThis.registered = v;
          export const onView = fn => globalThis.watch = fn;
          export const takeStep = s => globalThis.step = s;
          export const turnTo = name => watch(globalThis.now = name);
          export const view = () => globalThis.now;""",
        "format.js": "export const dateName = String, dayName = String, customName = String, categoryName = String, rupees = n => '₹'+n;",
        "names.js": "export const shownName = String, shownBeside = String;",
        "i18n.js": "export const t = String, language = () => 'en-IN', fill = (_, v) => JSON.stringify(v);",
        "player.js": """export const createPlayer = change => ({unlock(){},stop(){change(false)},
                        async play(){change(true);return true;}});""",
        "slip.js": "export const drawActions = () => {};",
        "mic.js": "export const micState = () => 'ready';",
    })
    assert run(tmp_path, "chat.js", files, (STATIC.parents[1] / "tests/chat_page.mjs").read_text()) == "ok"
