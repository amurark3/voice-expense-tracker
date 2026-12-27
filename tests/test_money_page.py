import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

from app.i18n import LANGUAGES
from tests.test_page import STATIC, words


def test_money_words():
    english = {k: v for k, v in words().items() if k.startswith("money_")}
    assert "money_interest_note" in english
    for language in LANGUAGES:
        translations = words(language)
        for key, text in english.items():
            assert translations[key].strip()
            assert sorted(re.findall(r"{\w+}", text)) == sorted(re.findall(r"{\w+}", translations[key]))


@pytest.mark.skipif(not shutil.which("node"), reason="Node is not installed")
def test_money_page(tmp_path):
    for name in ("money.js", "money_words.js", "money_fields.js", "dom.js", "format.js", "i18n.js", "languages.js", "labels.js"):
        shutil.copy(STATIC / name, tmp_path)
    (tmp_path / "package.json").write_text('{"type":"module"}')
    (tmp_path / "names.js").write_text("export const shownName = String, shownBeside = String;")
    (tmp_path / "sheets.js").write_text("export const openSheet = () => {}, closeSheet = () => {};")
    (tmp_path / "api.js").write_text("export const send = (...args) => globalThis.request(...args);")
    harness = Path(__file__).with_name("statement_page.mjs").read_text().split("import { connectStatements")[0]
    script = tmp_path / "test.mjs"
    locales = json.dumps({code: words(code) for code in LANGUAGES}, ensure_ascii=False)
    script.write_text(harness + Path(__file__).with_name("money_page.mjs").read_text() +
                      f"\nconst locales = {locales};\n" + Path(__file__).with_name("money_words.mjs").read_text() +
                      Path(__file__).with_name("money_choices.mjs").read_text())
    result = subprocess.run(["node", script], cwd=tmp_path, capture_output=True, text=True, timeout=10)
    assert not result.returncode, result.stderr
