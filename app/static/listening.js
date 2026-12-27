// The microphone's part of the conversation: from the tap that opens it to a clip that may be sent.
import { createHandsFree } from './handsfree.js';
import { quiet } from './sound.js';
import { micState, setMic, showLevel, showSecond } from './mic.js';
import { createRecorder, NoMicrophone } from './recorder.js';

const ACCIDENT_SECONDS = 0.7;
const COVERED = 'dialog[open], body[data-drawer=true]'; // the mic must not open where its button cannot be reached
const TOO_LONG_SECONDS = 29.5; // Sarvam takes at most 30

/** onClip(audio); onRest(hint) when nothing is to be sent; onFailed(code or null); onRefused() without permission. */
export function createListening({ onClip, onRest, onFailed, onRefused }) {
  let opening = 0; // permission may take a while, and the user may have moved on
  let open = false;

  /** Hands over to the conversation. */
  function end(report) {
    open = false;
    report();
  }

  const hands = createHandsFree({
    open: () => (document.querySelector(COVERED) ? hands.cancel() : begin(true)), finish, quiet,
    drop: () => {
      const wasOpen = open;
      discard();
      if (wasOpen) onRest();
    },
  });
  const recorder = createRecorder({
    onLevel: value => { showLevel(value); hands.level(value); }, onSecond: showSecond, onFull: finish, onLost: () => end(() => onFailed(null)),
  });

  async function begin(again = false) {
    if (!again) hands.tap();
    opening += 1;
    const mine = opening;
    open = true;
    setMic('working');
    try {
      await recorder.start(again);
    } catch (error) {
      if (mine !== opening) return;
      hands.cancel();
      if (!(error instanceof NoMicrophone)) end(() => onFailed(null));
      else {
        end(onRest);
        onRefused();
      }
      return;
    }
    if (mine === opening) {
      setMic('listening');
      hands.listening();
    }
    else recorder.drop();
  }

  async function finish() {
    if (micState() !== 'listening') return;
    setMic('working');
    const mine = opening;
    hands.sent();
    const clip = await recorder.stop(hands.active());
    if (mine !== opening) return;
    if (!clip || clip.seconds < ACCIDENT_SECONDS || clip.seconds > TOO_LONG_SECONDS) hands.cancel();
    if (!clip) end(() => onFailed(null));
    else if (clip.seconds < ACCIDENT_SECONDS) end(() => onRest('mic_too_short'));
    else if (clip.seconds > TOO_LONG_SECONDS) end(() => onFailed('too_large'));
    else end(() => onClip(clip.audio));
  }

  function discard() {
    opening += 1;
    open = false;
    recorder.drop();
    hands.cancel();
  }

  return { begin, finish, discard, hands, isOpen: () => open };
}
