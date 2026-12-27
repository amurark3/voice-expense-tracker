import json
import shutil
import subprocess
from pathlib import Path

import pytest

from app.i18n import LANGUAGES
from tests.test_page import STATIC, html, words


def test_bill_control_is_in_the_book_and_every_language_has_the_same_words():
    book = html().split('id="book"')[1]
    assert 'id="open-bill"' in book and 'accept="image/jpeg,image/png"' in book
    assert 'aria-labelledby="bill-title"' in book
    keys = {k for k in words() if k.startswith("bill_")}
    assert {"bill_open", "bill_check", "bill_unpaid", "bill_duplicate", "bill_equal"} <= keys
    for language in LANGUAGES:
        labels = words(language)
        start = next(i for i, key in enumerate(labels) if key.startswith("bill_"))
        assert set(list(labels)[start:start + len(keys)]) == keys
        assert all(labels[k].strip() for k in keys)
        assert "{amount}" in labels["bill_save"]
        assert "{count}" in labels["bill_items"] and "{count}" in labels["bill_item"]
        assert "{amount}" in labels["bill_extras"] and labels["bill_still"]
        assert "?" not in labels["bill_mismatch"] and labels["bill_confirm"].endswith("?")


@pytest.mark.skipif(not shutil.which("node"), reason="Node is not installed")
def test_bill_sheet_with_fake_browser_and_server(tmp_path):
    for name in ("bill.js", "bill_api.js", "bill_review.js", "dom.js", "format.js", "i18n.js",
                 "labels.js", "languages.js"):
        shutil.copy(STATIC / name, tmp_path / name)
    (tmp_path / "package.json").write_text(json.dumps({"type": "module"}))
    (tmp_path / "names.js").write_text("""
        export const shownName = String, shownBeside = String;
        export const askForNames = () => { globalThis.askedForNames = true; };
    """)
    (tmp_path / "loader.js").write_text("export const during = (node, work) => work;")
    (tmp_path / "sheets.js").write_text("""
        import { byId } from './dom.js';
        export const openSheet = id => { byId(id).open = true; };
        export const closeSheet = id => byId(id).close();
    """)
    script = shutil.copy(Path(__file__).with_name("bill_page.mjs"), tmp_path)
    result = subprocess.run(["node", script], cwd=tmp_path, capture_output=True, text=True, timeout=15)
    assert result.returncode == 0, result.stderr
