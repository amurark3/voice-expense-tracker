import json
import shutil
import subprocess
from pathlib import Path

from app.i18n import LANGUAGES
from tests.test_page import STATIC, html, words


def test_pay_page():
    assert 'id="menu-pay"' in html() and 'id="pay-sheet"' in html()
    assert html().index("paylink.js") < html().index('rel="stylesheet"')
    keys = [k for k in words() if k.startswith("pay_")]
    assert "pay_title" in keys and "pay_ask" in keys and "pay_try" in keys
    for code in LANGUAGES:
        labels = words(code)
        assert [k for k in labels if k.startswith("pay_")] == keys
        assert all(labels[k].strip() for k in keys)


def test_pay_clicks_with_fake_browser(tmp_path):
    for name in ("paymessage", "paylink", "pay", "payguide", "payvoice", "dom", "format", "money_fields",
                 "i18n", "languages", "labels", "views"):
        shutil.copy(STATIC / f"{name}.js", tmp_path)
    (tmp_path / "package.json").write_text('{"type":"module"}')
    stubs = {
        "names": "export const shownName = String, shownBeside = String;",
        "menu": "export const markMenu = () => {};",
        "goalpage": "export const pot = () => null;",
        "api": """export const addEntry = (...args) => globalThis.add(...args);
                  export const send = (...args) => globalThis.say(...args);""",
        "sheets": """import { byId } from './dom.js';
          export const openSheet = id => { byId(id).open = true; };
          export const closeSheet = id => byId(id).close();""",
        "recorder": """export class NoMicrophone extends Error {}
          export const createRecorder = callbacks => ({
            start: async () => { globalThis.listened++; }, drop: () => {},
            stop: async () => ({audio:new Blob(['sound']),seconds:2}) });""",
    }
    for key, text in stubs.items():
        (tmp_path / f"{key}.js").write_text(text)
    harness = Path(__file__).with_name("statement_page.mjs").read_text().split("import { connectStatements")[0]
    script = tmp_path / "test.mjs"
    script.write_text(harness + f"\nuseWords('en-IN',{json.dumps(words())});\n" +
                      Path(__file__).with_name("pay_page.mjs").read_text())
    result = subprocess.run(["node", script], cwd=tmp_path, capture_output=True, text=True, timeout=15)
    assert not result.returncode, result.stderr
