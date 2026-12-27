import shutil

import pytest

from tests.test_page_parts import run

pytestmark = pytest.mark.skipif(not shutil.which("node"), reason="Node is not installed")


def test_session_requires_a_tap_and_stops_on_silence(tmp_path):
    assert run(tmp_path, "handsfree.js", {}, """
      let now = 0, opened = 0, drops = 0, done = 0, muted = 0;
      const timers = new Map();
      globalThis.setTimeout = (fn, ms) => { timers.set(fn,now+ms); return fn; };
      globalThis.clearTimeout = fn => timers.delete(fn);
      const tick = ms => {
        now += ms;
        for (const [fn, at] of timers) if (at <= now && timers.delete(fn)) fn();
      };
      const hands = part.createHandsFree({
        open:()=>opened++, drop:()=>drops++, finish:()=>done++, quiet:()=>muted++
      });
      hands.answer(); hands.ended(); hands.tap(); hands.ended();
      const off = opened;
      hands.choose(true); hands.answer(); hands.ended();
      const unarmed = opened;
      hands.tap(); hands.listening(); hands.level(.4); hands.level(.4); hands.level(.4);
      tick(1500); hands.answer(); hands.ended(); hands.ended();
      hands.listening(); tick(5999);
      const before = drops;
      tick(1); hands.ended();
      report([off,unarmed,done,opened,before,drops,hands.active()]);
    """) == [0, 0, 1, 1, 0, 1, False]


def test_interruption_and_cancellation_do_not_reopen(tmp_path):
    assert run(tmp_path, "handsfree.js", {}, """
      let opened = 0, muted = 0, dropped = 0;
      const hands = part.createHandsFree({open:()=>opened++, quiet:()=>muted++, finish(){}, drop:()=>dropped++});
      hands.choose(true); hands.tap(); hands.answer();
      hands.level(.8); hands.level(.8); hands.level(.8); hands.ended();
      hands.listening(); hands.choose(false); hands.ended(); hands.answer(); hands.ended();
      report([opened, muted, dropped, hands.active()]);
    """) == [1, 1, 1, False]


def test_recorder_reuses_only_a_stream_already_granted_by_a_tap(tmp_path):
    around = {"device.js": "export function soundMode() {}"}
    assert run(tmp_path, "recorder.js", around, """
      let opens = 0, stops = 0;
      globalThis.window = globalThis;
      globalThis.document = {hidden:false};
      const stream = {getTracks:()=>[{stop:()=>stops++}]};
      Object.defineProperty(globalThis,'navigator',{value:{mediaDevices:{getUserMedia:async()=>{opens++;return stream;}}}});
      globalThis.MediaRecorder = class {
        static isTypeSupported(){return true;}
        addEventListener(type, fn){this[type+'Event']=fn;}
        start(){this.state='recording';}
        stop(){this.state='inactive';this.stopEvent();}
      };
      const rec = part.createRecorder({onLevel(){},onFull(){},onSecond(){},onLost(){}});
      await rec.start(true).catch(()=>{});
      const before = opens;
      await rec.start(); await rec.stop(true);
      await rec.start(true); rec.drop();
      await rec.start(true).catch(()=>{});
      report([before,opens,stops]);
    """) == [0,1,1]


def test_only_natural_completion_reopens_the_mic(tmp_path):
    around = {
        "player.js": """export function createPlayer(change, end) {
          globalThis.end = () => {change(false); end();};
          return {stop(){change(false)}, async play(){change(true)}};
        }""",
        "slip.js": "export const drawActions = () => {};",
        "mic.js": "export const micState = () => 'ready';",
    }
    assert run(tmp_path, "sound.js", around, """
      globalThis.document = {hidden:false};
      const events = [], wait = () => new Promise(setImmediate);
      const hands = {active:()=>true, answer:()=>events.push('voice'), ended:()=>events.push('listen'),
                     cancel:()=>events.push('cancel')};
      part.spokenReply(async ()=>'hello', hands); await wait(); end(); end();
      part.spokenReply(async ()=>'hello', hands); await wait(); part.quiet(); end();
      part.spokenReply(async ()=>null, hands); await wait();
      part.spokenReply(null, hands);
      report(events);
    """) == ["voice", "listen", "voice", "cancel", "cancel", "voice", "listen"]


@pytest.mark.parametrize("covered,begun", [("", 2), ("dialog[open]", 1), ("body[data-drawer=true]", 1)])
def test_the_mic_does_not_open_behind_a_sheet_or_the_menu(covered, begun, tmp_path):
    around = {
        "handsfree.js": """export const createHandsFree = acts => (globalThis.acts = acts,
          {tap(){}, listening(){}, sent(){}, level(){}, active:()=>true, cancel(){globalThis.cancelled = true;}});""",
        "sound.js": "export const quiet = () => {};",
        "mic.js": """export const setMic = () => {}, micState = () => 'ready', showLevel = () => {}, showSecond = () => {};""",
        "recorder.js": """export class NoMicrophone extends Error {}
          globalThis.starts = 0;
          export const createRecorder = () => ({async start(){starts++;}, drop(){}});""",
    }
    assert run(tmp_path, "listening.js", around, """
      globalThis.document = {querySelector: wanted => wanted.split(', ').includes('%s') ? {} : null};
      const listening = part.createListening({onClip(){}, onRest(){}, onFailed(){}, onRefused(){}});
      await listening.begin();
      acts.open();
      report([starts, Boolean(globalThis.cancelled)]);
    """ % covered) == [begun, begun == 1]
