"""The purchase sheet and its hand-off to the ordinary expense form, without a browser."""
import json
import shutil

import pytest

from app.i18n import LANGUAGES, placeholders, strings
from tests.test_page import html, script_text
from tests.test_page_parts import ENTRY_AROUND, run
from tests.test_savings_page import SHEET_AROUND

pytestmark = pytest.mark.skipif(not shutil.which("node"), reason="Node is not installed")


def test_opening_a_purchase_only_fills_a_new_editable_form(tmp_path):
    around = {**ENTRY_AROUND, "api.js": """
      export const addEntry = async (fields, id) => { writes.push([fields, id]); return {}; };
      export const deleteEntry = null, editEntry = null;"""}
    assert run(tmp_path, "entry.js", around, """
      const { byId } = await import('./dom.js');
      globalThis.writes = [];
      const sheet = part.createEntrySheet({ onDone() {} });
      const week = { today: '2026-12-26', customs: [] };
      sheet.open(null, week, week.today, { thing: 'headphones', amount: 300 });
      const field = (key) => byId('entry-' + key);
      const opened = [field('item').value, field('amount').value, field('delete').hidden, writes.length];
      field('item').value = 'earphones';
      field('amount').value = '299.50';
      const save = () => field('form').on.submit({ preventDefault() {} });
      save(); save();
      await new Promise(setImmediate);
      sheet.open(null, week);
      report([opened, writes, field('amount').value, field('item').value]);
    """) == [["headphones", "300", True, 0],
             [[{"item": "earphones", "amount": 299.5, "date": "2026-12-26"}, "id"]], "", ""]


AROUND = {
    **SHEET_AROUND,
    "habit_nudge.js": "export const nudge = () => null;",
    "api.js": """export const send = (path, options) => new Promise((resolve, reject) => {
      calls.push({path, ...options, resolve, reject});
    });""",
    "loader.js": "export const waitAt = () => () => {};",
    "buyvoice.js": """export const stopVoice = () => {}, unlock = () => {};
      export const readOut = (order, answer, stale) => voices.push({order, answer, stale});""",
    "dom.js": SHEET_AROUND["dom.js"].replace("value: '',", "value: '', dataset: {}, select() {}, before() {}, after() {}, append() {},"),
}

SETUP = """
  const { byId } = await import('./dom.js');
  globalThis.calls = [];
  globalThis.voices = [];
  globalThis.document = {querySelector: () => null};
  const drafts = [], failures = [];
  const partOf = (name) => byId('buy-' + name);
  const sheet = part.createBuySheet({ onBought: (one) => drafts.push(one), refresh: () => { failures.push('refresh'); return globalThis.reloaded?.(); } });
  const week = {today:'2026-12-26',language:'en-IN',entries:[],savings:{goal:{saving:3000},note:{}}};
  const answer = { id:'a', today:week.today, language:week.language, price:4000, takes:1140, advice:null,
    text:'Only the numbers', now:{today:360,tomorrow:572,goal:3000}, after:{today:0,tomorrow:0,goal:1860} };
  const cheap = { ...answer, id:'b', price:300, takes:0, text:'60 left', after:{today:60,tomorrow:512,goal:3000} };
  const click = (name) => partOf(name).on.click();
  const type = (value, thing='') => {
    partOf('price').value = value; partOf('thing').value = thing;
    partOf('form').on.input();
  };
  const check = () => partOf('form').on.submit({ preventDefault() {} });
  const settle = () => new Promise(setImmediate);
  const reply = async (index, result) => { calls[index].resolve(result); await settle(); };
  const read = (name) => partOf(name).textContent;
  sheet.redraw(week);
  click('open');
"""


def sheet(folder, script):
    return run(folder, "buysheet.js", AROUND, SETUP + script)


def test_price_is_required_and_the_thing_is_optional(tmp_path):
    assert sheet(tmp_path, """
      check();
      const invalid = [focused, read('error'), calls.length];
      type('300'); check(); check(); await reply(0, cheap);
      report([invalid, calls, read('answer'), voices.length]);
    """) == [["buy-price", "goal_ask_price", 0],
             [{"path": "/goal/check", "method": "POST", "json": {"amount": 300}}], "60 left", 1]


def test_two_prices_show_the_servers_numbers_and_neither_changes_the_book(tmp_path):
    assert sheet(tmp_path, """
      type('4000',' headphones '); check(); await reply(0, answer);
      const first = ['now-today','after-today','now-tomorrow','after-tomorrow','now-goal','after-goal','takes','answer'].map(read);
      click('another');
      const kept = [partOf('sheet').open, focused, partOf('thing').value.trim()];
      type('300','headphones'); check(); await reply(1, cheap);
      click('later');
      report([first, kept, read('after-today'), partOf('takes').hidden, partOf('sheet').open, drafts, calls.map(c=>c.json)]);
    """) == [["₹360", "₹0", "₹572", "₹0", "₹3000", "₹1860", 'buy_takes {"amount":"₹1140"}', "Only the numbers"],
             [True, "buy-price", "headphones"], "₹60", True, False, [],
             [{"amount": 4000, "thing": "headphones"}, {"amount": 300, "thing": "headphones"}]]


def test_a_slow_price_and_a_reply_after_close_are_ignored(tmp_path):
    assert sheet(tmp_path, """
      type('4000'); check(); type('300'); check();
      await reply(1, cheap); await reply(0, answer);
      const latest = [read('answer'), voices.map(v=>v.answer.id)];
      click('bought'); click('later'); await reply(2, cheap);
      report([latest, drafts, partOf('sheet').open]);
    """) == [["60 left", ["b"]], [], False]


def test_bought_rechecks_and_shows_changed_numbers_before_handing_off(tmp_path):
    assert sheet(tmp_path, """
      type('300','headphones'); check(); await reply(0, cheap);
      click('bought'); click('bought');
      const updated = {...cheap, id:'c', text:'50 left', after:{...cheap.after,today:50}};
      await reply(1, updated);
      const still = [read('after-today'), partOf('sheet').open, drafts.length];
      click('bought'); await reply(2, updated);
      report([still, calls.length, drafts, partOf('sheet').open]);
    """) == [["₹50", True, 0], 3, [{"thing": "headphones", "amount": 300}], False]


@pytest.mark.parametrize("change", [{"entries": [{"id": 3}]}, {"today": "2026-12-27"}, {"language": "hi-IN"},
                                     {"savings": {"goal": {"saving": 2500}, "note": {}}}])
def test_a_change_invalidates_even_an_unfinished_check(tmp_path, change):
    assert sheet(tmp_path, """
      type('300'); check();
      const next = {...week, ...CHANGE};
      sheet.redraw(next);
      await reply(1, {...cheap, today:next.today, language:next.language});
      await reply(0, answer);
      sheet.redraw({...next, savings:{goal:{over:true},note:null}});
      report([calls.length, read('answer'), partOf('sheet').open, drafts]);
    """.replace("CHANGE", json.dumps(change))) == [2, "60 left", False, []]


def test_a_failed_recheck_does_not_open_an_expense(tmp_path):
    assert sheet(tmp_path, """
      type('300'); check(); await reply(0, cheap); click('bought');
      calls[1].reject({code:'offline'}); await settle();
      report([drafts, read('error'), partOf('price').value, partOf('sheet').open]);
    """) == [[], "err_offline", "300", True]


def test_the_last_day_has_no_tomorrow_and_a_removed_goal_closes_the_sheet(tmp_path):
    assert sheet(tmp_path, """
      type('300'); check();
      await reply(0, {...cheap, now:{...cheap.now,tomorrow:null},after:{...cheap.after,tomorrow:null}});
      click('bought'); await reply(1, {...cheap,kind:'no_goal',now:null,after:null});
      report([read('now-tomorrow'), read('after-tomorrow'), drafts, partOf('sheet').open, failures]);
    """) == ["—", "—", [], False, ["refresh"]]


@pytest.mark.parametrize("code", LANGUAGES)
def test_every_language_has_the_whole_sheet(code):
    words, en = strings(code), strings("en-IN")
    keys = [name for name in en if name.startswith("buy_")]
    assert keys and list(words).index(keys[0]) == list(words).index("savings_day_over") + 1
    page = html() + script_text()
    for name in keys:
        assert name in page and words[name] and placeholders(words[name]) == placeholders(en[name])
        if code != "en-IN":
            assert words[name] != en[name]


def test_only_the_price_item_and_answer_id_go_to_speech(tmp_path):
    around = {
        "api.js": """export const whenFree = (job) => job();
          export const send = async (path, options) => { requests.push([path,options]); throw {code:'not_found'}; };""",
        "sound.js": """export const allowSound = () => {}, hush = () => {}, soundAction = () => [];
          export const say = (job) => { globalThis.voice = job(() => true).catch(()=>{}); };""",
        "dom.js": "export const byId = () => ({}), icon = () => null;",
        "i18n.js": "export const t = String;",
    }
    assert run(tmp_path, "buyvoice.js", around, """
      globalThis.requests = [];
      let stale = 0;
      part.readOut({amount:300, thing:'shoes'}, {id:'a', text:'Never send this'}, () => stale++);
      await voice;
      report([requests,stale]);
    """) == [[["/goal/check/speech?id=a", {"method": "POST", "json": {"amount": 300, "thing": "shoes"}}]], 1]


def test_a_price_from_the_conversation_goes_through_the_same_check(tmp_path):
    assert sheet(tmp_path, """
      click('later');
      sheet.ask({amount:4000, thing:'headphones', category:'home_items'});
      await reply(0, answer);
      click('another');
      const kept = partOf('thing').value;
      type('300', 'medicine'); check(); await reply(1, cheap);
      report([kept, calls.map(c=>c.json), voices.length, parts()]);
      function parts() { return [partOf('sheet').open, read('answer')]; }
    """) == ["headphones", [{"amount": 4000, "thing": "headphones", "category": "home_items"},
                           {"amount": 300, "thing": "medicine"}], 2, [True, "60 left"]]


def test_midnight_during_a_check_refreshes_the_book_and_repeats_the_price(tmp_path):
    assert sheet(tmp_path, """
      type('300'); check();
      const next = {...cheap, id:'next', today:'2026-12-27'};
      globalThis.reloaded = () => sheet.redraw({...week, today:next.today});
      await reply(0, next);
      await reply(1, next);
      report([failures, read('after-today'), voices.map(v=>v.answer.id), drafts]);
    """) == [["refresh"], "₹60", ["next"], []]


def test_the_dialog_gets_play_and_late_audio_is_dropped(tmp_path):
    from tests.test_page_parts import SOUND_AROUND
    assert run(tmp_path, "sound.js", SOUND_AROUND, """
      globalThis.document = { hidden:false };
      const labels = [];
      const draw = () => labels.push(part.soundAction()[0]?.label);
      let send;
      const old = part.say(() => new Promise(resolve => { send=resolve; }), [], null, draw);
      part.hush();
      await part.say(async () => 'new price', [], null, draw);
      send('old price'); await old;
      report([labels, played]);
    """) == [["mic_working", "mic_working", "play"], "new price"]


def test_a_correction_in_another_tab_prompts_a_refresh_without_sending_the_book(tmp_path):
    assert run(tmp_path, "bookchanges.js", {}, """
      const messages = [];
      let channel, refreshes = 0;
      globalThis.BroadcastChannel = class {
        constructor() { channel = this; }
        postMessage(value) { messages.push(value); }
      };
      part.watchChanges(() => refreshes++);
      part.changed('/goal/check', {price:300});
      part.changed('/week', {language:'hi-IN'});
      part.changed('/entries', {batch_id:42});
      part.changed('/sentences', {batch_id:null});
      part.changed('/batches/42/undo', null);
      part.changed('/settings', {language:'hi-IN'});
      channel.onmessage();
      report([messages,refreshes]);
    """) == [[None, None, None], 1]


def test_goal_impact_is_read_only_even_without_a_limit(tmp_path):
    assert sheet(tmp_path, """
      const goal={id:3,name:'Goa <img>',days:12,from:'2027-03-31',to:'2027-04-12',share:null};
      type('4000'); check(); await reply(0,{...answer,goal});
      const above=[read('impact'),read('later'),partOf('numbers').open];
      click('another'); type('300'); check(); await reply(1,{...cheap,goal:{...goal,days:0,to:goal.from}});
      const fits=read('impact');
      click('another'); type('300'); check();
      await reply(2,{...cheap,now:null,after:null,goal:{...goal,days:null,from:null,to:null,share:25}});
      report([above,fits,read('impact'),partOf('numbers').hidden,drafts]);
    """) == [['goals_cost {"count":12,"name":"Goa <img>"}', 'goals_wait {"name":"Goa <img>"}', False],
             'goals_fits', 'goals_share {"share":"25%","name":"Goa <img>"}', True, []]


def test_a_changed_goal_must_be_seen_even_if_the_check_id_is_unchanged(tmp_path):
    assert sheet(tmp_path, """
      const goal = {id:3,name:'Goa',days:1,from:'2027-03-31',to:'2027-04-01',share:null};
      type('300'); check(); await reply(0,{...cheap,goal});
      click('bought'); await reply(1,{...cheap,goal:{...goal,name:'Phone',id:4}});
      report([drafts,read('impact'),partOf('sheet').open]);
    """) == [[], 'goals_one_cost {"count":1,"name":"Phone"}', True]


def test_price_nudge_follows_the_answer_and_stays_out_of_the_order(tmp_path):
    around = {**AROUND, "habit_nudge.js": "export const nudge = value => value?.text;"}
    assert run(tmp_path, "buysheet.js", around, SETUP + """
      const shown = [];
      partOf('answer').closest = () => ({after: text => shown.push(text)});
      type('300', 'Tea'); check();
      await reply(0, {...cheap, nudge:{text:'Keep it for Goa'}});
      click('later');
      sheet.ask({amount:300,thing:'Tea',nudge:{text:'One fewer tea'}});
      await reply(1, cheap);
      report([shown,calls[1].json,voices[1].order,drafts]);
    """) == [['Keep it for Goa', 'One fewer tea'], {'amount': 300, 'thing': 'Tea'},
             {'amount': 300, 'thing': 'Tea'}, []]
