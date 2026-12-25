// Speaking the open question, the latest answer or the week, with a Play button when the phone refuses.
import { createPlayer } from './player.js';
import { drawActions } from './slip.js';

let sound = null; // what is ready to play
let fetchSound = null; // how to get it, when it is not here yet
let waiting = false;
let isSpeaking = false;
let turn = 0; // whatever belongs to an earlier turn is dropped when it arrives

const player = createPlayer((speaking) => {
  isSpeaking = speaking;
  drawActions();
});

/** Every tap that may lead to speech goes through here, so that phones allow it. */
export const allowSound = () => player.unlock();

export function hush() {
  turn += 1;
  sound = null;
  fetchSound = null;
  waiting = false;
  player.stop();
}

async function speak() {
  const mine = turn;
  if (!sound) {
    waiting = true;
    drawActions();
    let fetched = null;
    try {
      fetched = await fetchSound();
    } catch {
      // The words are on the screen already; Play stays there to try again.
    }
    if (mine !== turn) return;
    waiting = false;
    sound = fetched;
    drawActions();
  }
  if (sound && !document.hidden) await player.play(sound);
}

/** Only the Play button, for words that should not be spoken by themselves (again). */
export function offer(getSound) {
  hush();
  fetchSound = getSound;
}

export function say(getSound) {
  offer(getSound);
  return speak();
}

export function sayReady(blob) {
  hush();
  sound = blob;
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

export const pauseSound = () => player.stop();

/** The Play or Stop button for the slip, or nothing when there is nothing to hear. */
export function soundAction() {
  if (waiting || !(sound || fetchSound)) return [];
  return [{
    key: 'sound', label: isSpeaking ? 'stop' : 'play', picture: isSpeaking ? 'stop' : 'play', onClick: toggle,
  }];
}
