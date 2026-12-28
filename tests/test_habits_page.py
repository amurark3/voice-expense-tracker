import re
import shutil
import subprocess
from pathlib import Path

import pytest

from app.i18n import LANGUAGES, LATIN_LETTERS, placeholders
from tests.test_page import html, words


def test_habits_first_and_localised():
    assert html().index('id="menu-habits"') < html().index('id="menu-goals"')
    english = {k: v for k, v in words().items() if k.startswith("hpage_")}
    assert 'hpage_try' in english
    for lang in LANGUAGES:
        local = words(lang)
        for key, text in english.items():
            assert local[key].strip()
            assert sorted(placeholders(text)) == sorted(placeholders(local[key]))
            if lang not in LATIN_LETTERS:
                assert not re.search('[a-zA-Z]', re.sub(r'{\w+}', '', local[key]))


@pytest.mark.skipif(not shutil.which("node"), reason="Needs Node")
def test_habits_page():
    result = subprocess.run(['node', str(Path(__file__).with_name('habits.mjs'))],
                            capture_output=True, text=True, timeout=15)
    assert result.returncode == 0, result.stderr
