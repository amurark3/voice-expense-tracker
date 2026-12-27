"""Run the real goal views, forms and navigation with a small DOM and fake transport."""
import json
import shutil
import subprocess
from pathlib import Path

import pytest

from app.i18n import LANGUAGES, placeholders, strings
from tests.test_page import STATIC, html, script_text


@pytest.mark.parametrize('code', LANGUAGES)
def test_named_words(code):
    en, local = strings('en-IN'), strings(code)
    keys = [k for k in en if k.startswith('goals_')]
    assert 'goals_put' in keys and {k for k in local if k.startswith('goals_')} == set(keys)
    for key in keys:
        assert local[key] and sorted(placeholders(local[key])) == sorted(placeholders(en[key]))
        assert key in html() + script_text()
    assert 'munim' not in str(en).lower()


@pytest.mark.skipif(not shutil.which('node'), reason='Needs Node')
def test_goals(tmp_path):
    for name in ('goals', 'goalforms', 'goalpage', 'goalcards', 'goalway', 'habit_charts', 'sums', 'dom', 'views', 'menu', 'format', 'languages', 'i18n', 'labels'):
        shutil.copy(STATIC / f'{name}.js', tmp_path)
    (tmp_path / 'package.json').write_text('{"type":"module"}')
    (tmp_path / 'words.json').write_text(json.dumps(strings('en-IN')))
    (tmp_path / 'names.js').write_text('export const shownName=String,shownBeside=String;')
    (tmp_path / 'loader.js').write_text('export const waitAt=()=>()=>{};')
    (tmp_path / 'api.js').write_text('export const send=(...args)=>request(...args),undoBatch=id=>undo(id);')
    script = shutil.copy(Path(__file__).with_name('goals.mjs'), tmp_path)
    done = subprocess.run(['node', script], capture_output=True, text=True, timeout=15)
    assert done.returncode == 0, done.stderr


def test_full_goal_and_upcoming_speech_have_their_own_words():
    for code in LANGUAGES:
        words = strings(code)
        assert '{name}' in words['goals_opened']
        assert '{amount}' in words['goals_max_take']
        assert words['goals_another']
