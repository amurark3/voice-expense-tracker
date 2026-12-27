// How the mic button looks and what it says in each state.
import { byId, icon } from './dom.js';
import { t } from './i18n.js';

const LOOKS = {
  ready: { picture: 'mic', words: 'mic_ready' },
  listening: { picture: 'stop', words: 'mic_listening' },
  working: { picture: 'mic', words: 'mic_working' },
  done: { picture: 'check', words: 'mic_done' },
  answer: { picture: 'mic', words: 'mic_answer' },
  failed: { picture: 'retry', words: 'mic_failed' },
};
const STITCH = '6 4';
const ALL_STITCHES = 28;
const ROUND = 280;
const SWELL = 0.42;
const calm = window.matchMedia('(prefers-reduced-motion: reduce)');

let state = 'ready';
let hint = null;

export const micState = () => state;

function showStitches(count) {
  const sewn = Array(count).fill(STITCH).join(' ');
  byId('mic-stitches').setAttribute('stroke-dasharray', count === ALL_STITCHES ? STITCH : `${sewn} 0 ${ROUND}`.trim());
}

export function drawMic() {
  byId('mic-status').textContent = t(hint ?? LOOKS[state].words);
}

/** hint: the key of something to say instead of the usual words. */
export function setMic(next, instead = null) {
  state = next;
  hint = instead;
  byId('dock').dataset.state = next;
  byId('mic').setAttribute('aria-disabled', String(next === 'working'));
  byId('mic-icon').replaceChildren(icon(LOOKS[next].picture));
  byId('slip').inert = next === 'listening' || next === 'working';
  // A sheet opened now would cover the button that stops the recording.
  const listening = next === "listening";
  byId("menu-toggle").disabled = listening;
  if (document.body.dataset.drawer !== "true") byId("views").inert = listening;
  if (window.matchMedia("(width >= 900px)").matches) byId("menu").inert = listening;
  byId('mic-time').textContent = next === 'listening' ? '0:00' : '';
  showStitches(next === 'listening' ? 0 : ALL_STITCHES);
  drawMic();
}

export function showSecond(seconds) {
  byId('mic-time').textContent = `0:${String(seconds).padStart(2, '0')}`;
  showStitches(seconds);
}

export function showLevel(level) {
  byId('mic-level').style.transform = `scale(${calm.matches ? 1.08 : 1 + SWELL * level})`;
}
