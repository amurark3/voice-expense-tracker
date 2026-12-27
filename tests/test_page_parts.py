"""Single scripts of the page, run in Node beside small stand-ins for what they import."""
import json
import shutil
import subprocess

import pytest

from tests.test_page import STATIC

pytestmark = pytest.mark.skipif(not shutil.which("node"), reason="Node is not installed")

DOM = "export const el = () => ({ style: { setProperty() {} } });"
WORDS = "export const t = (key) => key; export const fill = (key) => key;"
FORMAT = "export const dayName = String, rupees = String;"
LABELS = "export const categoryNode = () => ({}), nameNode = categoryNode;"
NAMES = "export const shownName = String, askForNames = () => {}, learnNames = askForNames, chooseName = askForNames;"
SOUND_AROUND = {
    "player.js": """export const createPlayer = () => ({
      unlock() {}, stop() {}, play: async (sound) => { globalThis.played = sound; } });""",
    "mic.js": "export const micState = () => 'ready';",
    "slip.js": "export const drawActions = () => { globalThis.drawn?.(); };",
}


def run(folder, name, around, script):
    """What the script reports, with the real file of that name imported as `part`."""
    shutil.copy(STATIC / name, folder / name)
    (folder / "package.json").write_text('{"type": "module"}')
    for other, text in around.items():
        (folder / other).write_text(text)
    main = folder / "main.js"
    main.write_text(f"import * as part from './{name}';\nconst report = (value) => console.log(JSON.stringify(value));\n{script}")
    done = subprocess.run(["node", str(main)], capture_output=True, text=True, timeout=20)
    assert done.returncode == 0, done.stderr
    return json.loads(done.stdout)


def test_play_after_a_failed_voice_says_that_it_is_coming(tmp_path):
    assert run(tmp_path, "sound.js", SOUND_AROUND, """
      globalThis.document = { hidden: false };
      const pause = (ms) => new Promise((resolve) => { setTimeout(resolve, ms); });
      let works = false;
      const getSound = async () => { if (!works) throw { code: 'unavailable' }; await pause(60); return 'voice'; };
      await part.say(getSound, [[10, 'waiting']]);
      const failed = [part.soundComing(), part.soundAction().length];
      works = true;
      part.soundAction()[0].onClick();
      await pause(35);
      const meanwhile = part.soundComing();
      await pause(60);
      report([failed, meanwhile, part.soundComing(), globalThis.played]);
    """) == [[None, 1], "waiting", None, "voice"]


def test_waiting_words_never_pass_to_another_sound(tmp_path):
    assert run(tmp_path, "sound.js", SOUND_AROUND, """
      globalThis.document = { hidden: false };
      const pause = (ms) => new Promise((resolve) => { setTimeout(resolve, ms); });
      await part.say(async () => 'story', [[5, 'waiting']]);
      part.offer(async () => { await pause(60); return 'question'; });
      part.soundAction()[0].onClick();
      await pause(30);
      report(part.soundComing());
    """) is None


MONTH_AROUND = {
    "api.js": """export const getMonth = async (month) => { asked.push(month); return { month, categories: [], names: {} }; };
      export const getWeek = async () => ({ today: '2026-12-25' });""",
    "dom.js": """const nodes = {};
      export const byId = (id) => (nodes[id] ??= { dataset: {}, on: {}, addEventListener(name, job) { this.on[name] = job; },
        focus() {}, contains: () => false });""",
    "format.js": FORMAT, "names.js": NAMES, "i18n.js": WORDS, "sums.js": "export const beyondList = null, shiftMonth = null;",
    "loader.js": "export const waitAt = () => { waits.begun += 1; return () => { waits.ended += 1; }; };",
    "menu.js": "export const markMenu = (view) => { globalThis.marked = view; };",
    "monthpage.js": """export const createMonthPage = () => ({
      draw() {}, drawWaiting() {}, setTurning() {}, setNote() {} });""",
}
MONTH_PAGE = """
  const steps = [];
  globalThis.asked = [];
  globalThis.waits = { begun: 0, ended: 0 };
  const width = { matches: WIDE, addEventListener() {} };
  const settle = () => new Promise((resolve) => { setTimeout(resolve, 5); });
  globalThis.document = { activeElement: null };
  globalThis.window = { on: {}, addEventListener(name, job) { this.on[name] = job; }, matchMedia: () => width, scrollTo() {}, scrollY: 0,
    history: { state: STATE, pushState: () => steps.push('pushState'), replaceState: () => steps.push('replaceState'), back: () => steps.push('back') } };
  const { byId } = await import('./dom.js');
  const { addView, connectViews, goHome, takeStep, turnTo } = await import('./views.js');
  const month = part.createMonth({ serverDay: () => '2026-12-25' });
  addView('savings', { isState: (state) => state?.view === 'savings', show: () => turnTo('savings') });
  connectViews();
"""


def month_page(folder, script, wide=False, state="null"):
    shutil.copy(STATIC / "views.js", folder / "views.js")
    return run(folder, "month.js", MONTH_AROUND, MONTH_PAGE.replace("WIDE", json.dumps(wide)).replace("STATE", state) + script)


@pytest.mark.parametrize("state,step", [("null", "pushState"), ("{ month: '2026-12' }", "replaceState")])
def test_one_back_closes_the_month_also_after_a_reload(tmp_path, state, step):
    """state is what the phone kept from before the page was loaded."""
    assert month_page(tmp_path, "month.open(); report(steps);", state=state) == [step]


def test_two_quick_taps_on_the_week_go_back_only_once(tmp_path):
    assert month_page(tmp_path, """
      goHome();
      month.open();
      goHome(); goHome();
      window.on.popstate({ state: null });
      goHome();
      report([steps, marked]);
    """) == [["pushState", "back"], "week"]


def test_from_the_month_to_the_savings_one_back_still_leads_to_the_week(tmp_path):
    assert month_page(tmp_path, """
      month.open();
      takeStep({ view: 'savings' }); turnTo('savings');
      const there = [marked, byId('month').hidden, byId('pages').hidden];
      goHome();
      window.on.popstate({ state: null });
      report([steps, there, marked]);
    """) == [["pushState", "replaceState", "back"], ["savings", True, True], "week"]


def test_the_month_beside_the_week_is_brought_up_to_date_after_the_savings(tmp_path):
    assert month_page(tmp_path, """
      month.refresh(); await settle();
      takeStep({ view: 'savings' }); turnTo('savings');
      month.refresh(); await settle();
      const hidden = [asked.length, byId('month').hidden];
      window.on.popstate({ state: null }); await settle();
      report([hidden, asked.length, byId('month').hidden]);
    """, wide=True) == [[1, True], 2, False]


def test_on_a_phone_the_month_is_asked_for_only_when_opened(tmp_path):
    assert month_page(tmp_path, """
      month.refresh();
      await settle();
      const before = [asked.length, byId('month').hidden];
      month.open();
      await settle();
      report([before, asked, byId('month').hidden, byId('pages').hidden, waits]);
    """) == [[0, True], ["2026-12"], False, True, {"begun": 1, "ended": 1}]


def test_on_a_wide_screen_the_month_lies_beside_the_week(tmp_path):
    assert month_page(tmp_path, """
      month.refresh();
      await settle();
      report([asked, byId('month').hidden, byId('pages').hidden, marked, steps]);
    """, wide=True) == [["2026-12"], False, False, "week", []]


ENTRY_AROUND = {
    "api.js": "export const addEntry = null, deleteEntry = null, editEntry = null;",
    "daychoice.js": "export const createDayChoices = () => () => {};",
    "dom.js": """const fields = {};
      export const byId = (id) => (fields[id] ??= { value: '', on: {}, setAttribute() {}, focus() {}, replaceChildren() {},
        addEventListener(name, job) { this.on[name] = job; } });
      export const el = () => ({}), newId = () => 'id';""",
    "format.js": "export const CATEGORIES = [], readAmount = (text) => Number(text) || null;",
    "loader.js": "export const during = (node, job) => job;",
    "labels.js": LABELS, "names.js": NAMES, "i18n.js": WORDS, "sheets.js": "export const closeSheet = () => {}, openSheet = () => {};",
}


@pytest.mark.parametrize("item,amount,category,said", [
    ("", "40", "food", "err_no_name"), ("tea", "40", "new category", "err_no_name"),
    ("tea", "", "food", "err_invalid"), ("", "", "food", "err_invalid")])
def test_the_form_says_what_is_missing(tmp_path, item, amount, category, said):
    assert run(tmp_path, "entry.js", ENTRY_AROUND, f"""
      const {{ byId }} = await import('./dom.js');
      part.createEntrySheet({{}}).open(null, {{ today: '2026-12-25', customs: [] }});
      Object.entries({json.dumps({"item": item, "amount": amount, "category": category})})
        .forEach(([name, value]) => {{ byId(`entry-${{name}}`).value = value; }});
      byId('entry-form').on.submit({{ preventDefault() {{}} }});
      report(byId('entry-error').textContent);
    """) == said


def test_a_form_that_is_open_changes_its_language_and_keeps_what_was_typed(tmp_path):
    around = {**ENTRY_AROUND,
              "i18n.js": "export const t = (key) => `${globalThis.code} ${key}`;",
              "names.js": "export const shownName = (name) => `${globalThis.code} ${name}`, askForNames = () => {}, chooseName = null;"}
    assert run(tmp_path, "entry.js", around, """
      const { byId } = await import('./dom.js');
      const week = { today: '2026-12-25', customs: [] };
      globalThis.code = 'en';
      const sheet = part.createEntrySheet({});
      byId('entry-sheet').open = true;
      sheet.open({ id: 1, item: 'chai', amount: 40, category: 'fuel', date: '2026-12-24' }, week);
      byId('entry-amount').value = '55';
      byId('entry-category').value = 'trips';
      globalThis.code = 'hi';
      sheet.redraw(week);
      const untouched = byId('entry-item').value;
      byId('entry-item').value = 'my words';
      globalThis.code = 'ta';
      sheet.redraw(week);
      report([byId('entry-title').textContent, untouched, byId('entry-item').value, byId('entry-amount').value, byId('entry-category').value]);
    """) == ["ta edit_title", "hi chai", "my words", "55", "trips"]


MONTH_FORMAT = """export const dayName = String, rupees = String, dateName = String, dayNumber = String, monthName = String,
  monthWord = String, paiseAmount = (paise) => String(paise / 100);"""
MONTH_PAGE_AROUND = {
    "chart.js": """export const categoryBar = (share) => ({ share: share.category }), categoryKeys = () => null, changeNote = () => null,
      dayCalendar = () => [];""",
    "charttip.js": "export const createTips = () => ({ show() {}, hide() {} });",
    "monthbars.js": "export const monthBars = () => [];", "monthline.js": "export const monthLine = () => [];",
    "dom.js": """const node = (id) => ({ id, dataset: {}, style: { setProperty() {} }, classList: { toggle() {} }, children: [], textContent: '',
        appendChild: (child) => child, replaceChildren(...all) { this.children = all; }, append() {}, setAttribute() {}, removeAttribute() {},
        contains: () => true, querySelectorAll: () => [], focus() { document.activeElement = this; } });
      const nodes = {};
      export const byId = (id) => (nodes[id] ??= node(id));
      export const el = (tag, attributes, ...children) => { const one = node(attributes.class ?? tag); one.children = children; if (attributes.role) nodes.news = one; return one; };
      export const button = ({ key }) => node(key), icon = () => node('icon');""",
    "format.js": MONTH_FORMAT, "i18n.js": WORDS, "names.js": NAMES,
    "labels.js": "export const categoryNode = (tag, name) => ({ textContent: name }), phrase = (key, values) => [key, ...Object.values(values)];",
    "week.js": "export const LONG_AMOUNT = 9, day = () => ({}), row = day;",
}
MONTH_PAGE_START = """
  globalThis.document = { activeElement: { dataset: {} } };
  const { byId } = await import('./dom.js');
  const found = (count, first = '2026-01') => ({ month: '2026-12', first, last: '2026-12', today: '2026-12-25', total: 100, compare: null, money: { months: [{}] }, entries: [{ date: '2026-12-25', category: 'c0', amount: 100 }],
    days: [{ date: '2026-12-25', amount: 100 }], categories: Array.from({ length: count }, (_, n) => ({ category: `c${n}`, amount: 100 - n })) });
  const chosen = { day: null, category: null, all: false };
"""


def month_drawing(folder, script):
    shutil.copy(STATIC / "sums.js", folder / "sums.js")
    return run(folder, "monthpage.js", MONTH_PAGE_AROUND, MONTH_PAGE_START + script)


def test_a_chosen_category_is_told_to_screen_readers(tmp_path):
    assert month_drawing(tmp_path, """
      const page = part.createMonthPage({ isRoomy: () => false });
      page.draw(found(2), chosen);
      page.draw(found(2), { ...chosen, category: 'c1' });
      report(byId('news').textContent);
    """) == "c1, 99"


@pytest.mark.parametrize("roomy,count,shown", [(False, 9, 6), (True, 9, 9), (True, 30, 14), (False, 6, 6)])
def test_a_wide_screen_shows_more_categories(tmp_path, roomy, count, shown):
    assert month_drawing(tmp_path, f"""
      part.createMonthPage({{ isRoomy: () => {json.dumps(roomy)} }}).draw(found({count}), chosen);
      report(byId('month-split').children.find((one) => one.id === 'split').children.length);
    """) == shown


def test_the_focus_goes_to_the_name_when_there_is_no_earlier_month(tmp_path):
    assert month_drawing(tmp_path, """
      const page = part.createMonthPage({ isRoomy: () => false });
      page.draw(found(2), chosen);
      byId('month-before').focus();
      page.draw(found(2, '2026-12'), chosen);
      report(document.activeElement.id);
    """) == "month-name"


@pytest.mark.parametrize("change,until,most,said", [
    (3150, 28, "c1", ["mpage_more", " ", "mpage_most", "c1"]), (-3150, 28, None, ["mpage_less"]), (0, 28, None, ["mpage_same"]),
    (5, None, None, ["mpage_whole_more"]), (None, None, None, ["mpage_one_day_on", "2026-12-25", "c0"])])
def test_one_true_sentence_on_the_cover(tmp_path, change, until, most, said):
    against = None if change is None else {"month": "2026-11", "until": until, "change": change, "most": most, "categories": {}}
    assert month_drawing(tmp_path, f"""
      part.createMonthPage({{ isRoomy: () => false }}).draw({{ ...found(1), compare: {json.dumps(against)} }}, chosen);
      report(byId('month-than').children.map((one) => one.textContent ?? one));
    """) == said


def test_an_empty_month_says_so_once(tmp_path):
    assert month_drawing(tmp_path, """
      part.createMonthPage({ isRoomy: () => false }).draw({ ...found(0), total: 0, days: [], entries: [] }, chosen);
      report([byId('month-than').children, byId('month-list').hidden]);
    """) == [["nothing_this_month"], True]


def test_the_slip_carries_what_the_goal_leaves_for_today(tmp_path):
    around = {"slip.js": "export const currentSlip = () => null;", "sound.js": "export const soundAction = () => [];"}
    assert run(tmp_path, "slips.js", around, """
      const { left, text, changes } = part.changeSlip({ changes: [{}], goal_note: { text: 'x' } }, { byHand: true });
      report([left, text, changes.length, part.changeSlip({ changes: [] }, {}).left]);
    """) == [{"text": "x"}, None, 1, None]


def test_the_slip_writes_amounts_as_the_page_does(tmp_path):
    around = {"dom.js": """const places = {};
        const node = (tag, about, ...inside) => ({ tag, inside, style: {}, classList: { toggle() {} }, addEventListener() {},
          contains: () => false, querySelector: () => null, append() {}, replaceChildren(...all) { this.inside = all; } });
        export const el = node, button = () => ({}), icon = () => ({}), byId = (id) => (places[id] ??= node(id));""",
              "i18n.js": "export const language = () => 'en-IN', t = (key) => key; export const fill = (key, gaps) => `${key} ${Object.values(gaps).join(' ')}`;",
              "labels.js": "export const categoryNode = null, categoryPair = null, nameNode = null, namePair = null;",
              "names.js": "export const shownName = String, askForNames = () => {};", "sound.js": "export const soundComing = () => null;",
              "loader.js": "export const during = null;"}
    shutil.copy(STATIC / "format.js", tmp_path / "format.js")
    around["habit_nudge.js"] = "export const nudge = () => null;"
    assert run(tmp_path, "slip.js", around, """
      globalThis.document = { activeElement: null };
      const { byId } = await import('./dom.js');
      part.setSlip({ left: { text: 'goal_slip_over', amounts: { amount: 1310, daily: 295.5 } }, actions: () => [] });
      report(byId('slip-words').inside.map((one) => one.inside));
    """) == [["goal_slip_over ₹1,310 ₹295.50"]]
