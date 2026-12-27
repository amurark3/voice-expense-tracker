// Speaking the open question, the latest answer or the week, with a Play button when the phone refuses.
import { createPlayer } from './player.js';
import { micState } from './mic.js';
import { drawActions } from './slip.js';

let inSheet = null;
const drawSound = () => (inSheet ?? drawActions)();

let afterReply = null;
let reader = null;
function finishReader() {
  const old = reader;
  reader = null;
  old?.('idle');
}

let sound = null; // what is ready to play
let fetchSound = null; // how to get it, when it is not here yet
let waiting = false;
let isSpeaking = false;
let waitingLines = []; // what to say while this sound is made, also when Play is tapped again
let coming = null; // the words to show meanwhile, as a translation key
let timers = [];
let onOver = null; // told once, when the voice begins or will not come
let turn = 0; // whatever belongs to an earlier turn is dropped when it arrives

const player = createPlayer((speaking) => {
  isSpeaking = speaking;
  if (speaking) reader?.('playing');
  else finishReader();
  drawSound();
}, () => {
  const done = afterReply;
  afterReply = null;
  done?.ended();
});

/** Every tap that may lead to speech goes through here, so that phones allow it. */
export const allowSound = () => player.unlock();

/** Quiet words that say the voice is on its way, one after the other: [[after ms, key], ...] */
function announce(lines) {
  timers.forEach(clearTimeout);
  coming = null;
  timers = lines.map(([after, key]) => setTimeout(() => {
    coming = key;
    drawSound();
  }, after));
}

export const soundComing = () => coming;

function waitOver() {
  const tell = onOver;
  onOver = null;
  tell?.();
}

export function hush() {
  announce([]);
  afterReply?.cancel();
  afterReply = null;
  finishReader();
  turn += 1;
  sound = null;
  fetchSound = null;
  waitingLines = [];
  waiting = false;
  player.stop();
  waitOver();
  if (inSheet) {
    inSheet = null;
    drawActions();
  }
}

/** While the microphone is open nothing may be heard, or it would end up in the recording. */
const mayPlay = () => !document.hidden && !['listening', 'working'].includes(micState());

async function speak() {
  const mine = turn;
  if (!sound) {
    waiting = true;
    announce(waitingLines);
    drawSound();
    let fetched = null;
    try {
      fetched = await fetchSound(() => mine === turn);
    } catch (error) {
      // The words are on the screen already. Play stays there to try again, unless that cannot help today.
      if (error.code === 'limit' && mine === turn) fetchSound = null;
    }
    if (mine !== turn) return;
    waiting = false;
    announce([]);
    sound = fetched;
    drawSound();
  }
  if (sound && mayPlay()) await player.play(sound);
  if (mine === turn) {
    if (!isSpeaking) finishReader();
    waitOver();
  }
}

/** Only the Play button, for words that should not be spoken by themselves (again). */
export function offer(getSound) {
  hush();
  fetchSound = getSound;
}

/** over() is called once: when the voice begins, fails, or gives way to something else. */
export function say(getSound, lines = [], over = null, drawSheet = null) {
  offer(getSound);
  inSheet = drawSheet;
  waitingLines = lines;
  onOver = over;
  return speak();
}

function toggle() {
  if (isSpeaking) {
    player.stop();
    return;
  }
  player.unlock();
  speak();
}

/** Stops speech, also what is still on its way. Play stays. */
export function quiet() {
  afterReply?.cancel();
  afterReply = null;
  finishReader();
  turn += 1;
  waiting = false;
  announce([]);
  player.stop();
  waitOver();
  drawSound();
}

/** The Play or Stop button for the slip, a sign while the voice is on its way, or nothing when there is nothing to hear. */
export function soundAction() {
  if (waiting) return coming ? [] : [{ key: 'sound', label: 'mic_working', busy: true, onClick() {} }];
  if (!(sound || fetchSound)) return [];
  return [{
    key: 'sound', label: isSpeaking ? 'stop' : 'play', picture: isSpeaking ? 'stop' : 'play', onClick: toggle,
  }];
}

export function readTurn(fetch, paint) {
  offer(fetch);
  reader = paint;
  reader('loading');
  return speak();
}

export function spokenReply(fetch, hands) {
  if (!fetch) {
    if (hands.active()) {
      hands.answer();
      hands.ended();
    }
    return;
  }
  if (!hands.active()) return say(fetch);
  const playing = say(fetch);
  const mine = turn;
  afterReply = hands;
  playing.then(() => {
    if (mine !== turn || !afterReply) return;
    if (isSpeaking) hands.answer();
    else {
      afterReply = null;
      hands.cancel();
    }
  });
}
