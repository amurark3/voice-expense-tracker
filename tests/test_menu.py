"""The menu bar, the words for ending a choice, and the widths at which the page changes."""
import re

import pytest

from app.i18n import LANGUAGES, LATIN_LETTERS, strings
from tests.test_page import STATIC, html, script_text
from tests.test_page_parts import run

NAV = re.compile(r'<nav id="menu".*?</nav>', re.S)
ENTRIES = {"menu-home": "home", "menu-habits": "habits", "menu-pay": "soon", "menu-goals": "savings", "menu-bill": "camera", "open-statement": "statement", "open-add": "form", "open-income": "coins",
           "menu-week": "week", "menu-month": "month", "menu-chat": "chat", "menu-language": "language"}


def test_the_menu_has_a_picture_and_words_for_each_place():
    menu = NAV.search(html()).group(0)
    found = dict(re.findall(r'<button type="button" id="([\w-]+)"[^>]*data-icon="(\w+)"', menu))
    assert found.pop("menu-close") == "close"
    assert found == ENTRIES
    assert menu.count("menu-words") == len(ENTRIES)


def test_nothing_else_leads_to_the_month_or_the_languages():
    assert not re.search(r'id="(open-month|open-settings|month-back)"', html())


@pytest.mark.parametrize("code", LANGUAGES)
def test_words_of_the_menu_and_of_clear_filter_are_short(code):
    words = strings(code)
    assert 0 < len(words["menu_month"]) <= 10
    assert 0 < len(words["clear_filter"]) <= 20
    assert "whole_month" not in words


def test_clear_filter_is_written_in_the_script_of_each_language():
    texts = {code: strings(code)["clear_filter"] for code in LANGUAGES}
    assert len(set(texts.values())) == len(LANGUAGES)
    assert all(not re.search("[A-Za-z]", text) for code, text in texts.items() if code not in LATIN_LETTERS)


def test_the_scripts_and_the_styles_change_at_the_same_width():
    condition = re.search(r"matchMedia\('(\(min-width: [^']+)'\)", script_text()).group(1)
    assert "min-height" in condition, "a phone held sideways is not a desk"
    assert f"@media {condition} {{" in (STATIC / "desk.css").read_text(encoding="utf-8")


def test_the_menu_is_announced_as_a_menu_and_the_name_stands_on_the_cover():
    assert 'data-i18n-label="menu"' in NAV.search(html()).group(0)
    assert re.search(r'<header id="cover".*?lettering\.svg.*?</header>', html(), re.S)


@pytest.mark.parametrize("code", LANGUAGES)
def test_each_failure_has_words_of_its_own(code):
    words = strings(code)
    assert len({words[key] for key in ("err_story", "err_language", "err_unavailable", "err_start")}) == 4


def test_words_that_nothing_shows_are_gone():
    assert not {"settings", "picker_title", "picker_hint"} & strings("en-IN").keys()


MENU_AROUND = {
    "dom.js": """const nodes = {};
      export const byId = (id) => (nodes[id] ??= { id, dataset: id==='menu-bill'?{trigger:'open-bill'}:{},
        querySelectorAll(){return ['menu-week','menu-month','menu-goals','open-add','menu-bill'].map(byId)}, has: {}, on: {}, addEventListener(name, job) { this.on[name] = job; },
        setAttribute(name, value) { this.has[name] = value; }, removeAttribute(name) { delete this.has[name]; } });""",
    "i18n.js": "export const language = () => 'ml-IN';",
    "languages.js": "export const LANGUAGES = [{ code: 'hi-IN', name: 'हिन्दी' }, { code: 'ml-IN', name: 'മലയാളം' }];",
}


def test_the_menu_marks_one_place_and_names_the_language_in_its_own_script(tmp_path):
    assert run(tmp_path, "menu.js", MENU_AROUND, """
      const { byId } = await import('./dom.js');
      part.markMenu('month');
      part.markMenu('week');
      part.drawMenu();
      report([byId('menu-week').has, byId('menu-month').has, byId('menu-language-name').textContent]);
    """) == [{"aria-current": "page"}, {}, "മലയാളം"]


def test_sidebar_routes_views_and_imports_without_a_second_tap(tmp_path):
    assert run(tmp_path, 'menu.js', MENU_AROUND, """
      const {byId} = await import('./dom.js');
      const log = [];
      byId('open-bill').click = () => log.push('file');
      part.connectMenu(job=>{log.push('close'); job?.()}, {goals:()=>log.push('goals')});
      byId('menu-goals').on.click();
      byId('open-add').on.click();
      byId('menu-bill').on.click();
      report(log);
    """) == ['close', 'goals', 'close', 'close', 'file']
