import re
import shutil
import subprocess
from pathlib import Path

import pytest

from app.i18n import LANGUAGES
from tests.test_page import STATIC, html, words


def test_statement_sheet_and_words():
    assert 'id="open-statement"' in html() and 'aria-labelledby="statement-title"' in html()
    keys = [k for k in words() if k.startswith("statement_")]
    assert "statement_locked" in keys and "statement_tip" in keys
    for language in LANGUAGES:
        labels = words(language)
        assert [key for key in labels if key.startswith("statement_")] == keys
        for key in keys:
            assert labels[key].strip()
            assert sorted(re.findall(r"{\w+}", labels[key])) == sorted(re.findall(r"{\w+}", words()[key]))
        assert "{reader}" in labels["statement_privacy"] and "{pdf}" in labels["statement_privacy"]


def test_a_locked_file_gets_two_ways_out_and_no_password_is_asked_for():
    sheet = html().split('id="statement-sheet"')[1].split("</dialog>")[0]
    assert 'type="password"' not in sheet and ".xlsx" in sheet and ".xls," in sheet
    for language in LANGUAGES:
        labels = words(language)
        assert "{pdf}" in labels["statement_unlock_print"]
        assert "{csv}" in labels["statement_unlock_bank"] and "{excel}" in labels["statement_unlock_bank"]


def test_the_page_says_where_a_statement_is_found():
    for language in LANGUAGES:
        assert "{word}" in words(language)["statement_where"]
    script = (STATIC / "statement.js").read_text()
    assert "help('open')" in script and "statement_format: ['statement_where'" in script


def test_the_note_after_an_import_says_saved_once():
    """With money in or a card bill the answer already is that sentence."""
    assert "result.answer === t('money_saved')" in (STATIC / "habits.js").read_text()


@pytest.mark.skipif(not shutil.which("node"), reason="Node is not installed")
def test_statement_page_with_fake_browser(tmp_path):
    for name in ("statement.js", "statement_review.js", "money_fields.js", "bill_api.js", "dom.js", "format.js", "i18n.js",
                 "languages.js", "labels.js"):
        shutil.copy(STATIC / name, tmp_path)
    (tmp_path / "package.json").write_text('{"type":"module"}')
    (tmp_path / "names.js").write_text("export const shownName = String, shownBeside = String;")
    (tmp_path / "loader.js").write_text("export const during = (node, work) => work;")
    (tmp_path / "sheets.js").write_text("""
        import { byId } from './dom.js';
        export const openSheet = id => { byId(id).open = true; };
        export const closeSheet = id => byId(id).close();
    """)
    script = shutil.copy(Path(__file__).with_name("statement_page.mjs"), tmp_path)
    result = subprocess.run(["node", script], cwd=tmp_path, capture_output=True, text=True, timeout=15)
    assert result.returncode == 0, result.stderr
