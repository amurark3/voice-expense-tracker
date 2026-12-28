"""Static checks on the page: nothing unsafe, nothing untranslated, nothing from another site."""
import json
import re
from pathlib import Path

import pytest

from app.errors import STATUS
from app.i18n import LANGUAGES
from app.rules import CATEGORIES, MAX_CATEGORY, MAX_ITEM

STATIC = Path(__file__).parent.parent / "app" / "static"
SCRIPTS = sorted(STATIC.glob("**/*.js"))
STYLES = sorted(STATIC.glob("**/*.css"))
MAX_LINES = 300
UNSAFE = r"innerHTML|outerHTML|insertAdjacentHTML|document\.write|createContextualFragment|\beval\b|new Function|setAttribute\(.style"
OUTSIDE = r"https?:|[\"'`(]//\w"


def html() -> str:
    return (STATIC / "index.html").read_text(encoding="utf-8")


def script_text() -> str:
    return "\n".join(path.read_text(encoding="utf-8") for path in SCRIPTS)


def words(code: str = "en-IN") -> dict[str, str]:
    return json.loads((STATIC / "i18n" / f"{code}.json").read_text(encoding="utf-8"))


def js_list(name: str) -> str:
    return re.search(rf"export const {name} = [\[{{](.*?)[\]}}];", script_text(), re.S).group(1)


def test_the_page_has_scripts_and_styles():
    assert SCRIPTS and STYLES


@pytest.mark.parametrize("path", SCRIPTS, ids=lambda p: p.name)
def test_scripts_are_safe_and_short(path):
    text = path.read_text(encoding="utf-8")
    assert not re.search(UNSAFE, text)
    assert not re.search(OUTSIDE, text)
    assert len(text.splitlines()) < MAX_LINES


@pytest.mark.parametrize("path", STYLES, ids=lambda p: p.name)
def test_styles_load_nothing_from_outside(path):
    assert not re.search(OUTSIDE + r"|@import|@font-face", path.read_text(encoding="utf-8"))


def test_the_html_has_nothing_the_security_policy_blocks():
    # Only the preview of a shared link needs whole addresses, and those are our own. The browser loads nothing for them.
    shared = r'<meta property="og:(?:url|image)" content="https://bahi-khata-voice\.vercel\.app/[\w./]*">'
    assert len(re.findall(shared, html())) == 2
    assert not re.search(OUTSIDE, re.sub(shared, "", html()))
    assert not re.search(r"<style|\sstyle=|\son\w+=|javascript:", html())
    assert all("src=" in tag for tag in re.findall(r"<script[^>]*>", html()))


def test_every_label_in_the_html_is_translated():
    used = set(re.findall(r'data-i18n(?:-\w+)?="([^"]+)"', html()))
    assert used and used <= set(words())


def test_every_label_in_the_scripts_is_translated():
    used = set(re.findall(r"\bt\(['\"](\w+)['\"]", script_text()))
    used |= set(re.findall(r"['\"]((?:mic|err|change|field|cat|try|copy|add|typed|story|off)_\w+)['\"]", script_text()))
    assert used and used <= set(words())


@pytest.mark.parametrize("code", LANGUAGES)
def test_categories_and_errors_have_words(code):
    needed = {f"cat_{key}" for key in CATEGORIES} | {f"err_{key}" for key in STATUS} | {"err_offline"}
    assert needed <= set(words(code))


def test_the_page_offers_the_same_categories_and_languages_as_the_server():
    assert re.findall(r"'(\w+)'", js_list("CATEGORIES")) == list(CATEGORIES)
    text = r"'((?:\\'|[^'])+)'"
    offered = re.findall(rf"code: {text}, name: {text}, tagline: {text},\s+trouble: {text}", js_list("LANGUAGES"))
    assert {code: name for code, name, _, _ in offered} == LANGUAGES
    for code, _, tagline, trouble in offered:
        assert tagline.replace("\\'", "'") == words(code)["tagline"]
        assert trouble.replace("\\'", "'") == words(code)["err_start"]


def test_the_form_limits_match_the_server():
    assert f'id="entry-item" name="item" type="text" maxlength="{MAX_ITEM}"' in html()
    assert f'id="entry-new" name="new_category" type="text" maxlength="{MAX_CATEGORY}"' in html()


def test_the_page_and_all_its_files_are_served(make):
    client = make()
    page = client.get("/")
    assert page.status_code == 200
    files = re.findall(r'(?:src|href)="(/static/[^"]+)"', page.text)
    imports = {f"/static/{name}" for name in re.findall(r"from '\./([\w.-]+)'", script_text())}
    assert files and imports
    for path in {*files, *imports}:
        assert client.get(path).status_code == 200, path
