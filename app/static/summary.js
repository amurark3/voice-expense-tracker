// "Hear my week": asks for the summary, and gives way when the user speaks instead.
import { getSummary, getSummarySound, whenFree } from './api.js';
import { byId } from './dom.js';
import { t } from './i18n.js';
import { waitAt } from './loader.js';
import { allowSound } from './sound.js';

// While the voice is made, which can take half a minute. A clip made earlier arrives before the first line.
export const WAITING = [[400, 'story_wait_1'], [5000, 'story_wait_2'], [12000, 'story_wait_3']];

/** The button keeps its width, so that nothing beside it moves. Returns what ends the sign. */
function showWaiting() {
  const place = byId('hear');
  const words = place.querySelector('span');
  place.style.minWidth = `${Math.ceil(place.offsetWidth)}px`;
  words.textContent = t('mic_working');
  const end = waitAt(place);
  return () => {
    end();
    words.textContent = t('hear_week');
    place.style.minWidth = '';
  };
}

/** onSummary({ text, getSound }, over) at once, or onSummary(null) for an empty week; onFailed(code).
    over() is to be called when the voice begins or will not come. */
export function createSummary({ onSummary, onFailed }) {
  let turn = 0;
  let again = false;
  let endWait = null; // from the tap until the voice begins

  function rest() {
    endWait?.();
    endWait = null;
  }

  function drop() {
    turn += 1;
    rest();
  }

  /** The server keeps only the last text: not this one after a change of language or in another tab.
      Then both are asked for once more. */
  async function getSound(id, isWanted) {
    try {
      const sound = await whenFree(() => getSummarySound(id), isWanted);
      again = false;
      return sound;
    } catch (error) {
      if (error.code === 'not_found' && isWanted()) {
        // After a second miss it stops, and the next tap on Play may try anew.
        again = !again;
        if (again) hear();
      }
      throw error;
    }
  }

  async function hear() {
    allowSound();
    turn += 1;
    const mine = turn;
    const isWanted = () => mine === turn;
    endWait ??= showWaiting();
    try {
      const summary = await whenFree(getSummary, isWanted);
      if (!isWanted()) return;
      if (!summary) rest();
      onSummary(summary && { text: summary.text, getSound: (wanted) => getSound(summary.id, wanted) }, () => { if (isWanted()) rest(); });
    } catch (error) {
      if (!isWanted()) return;
      rest();
      onFailed(error.code ?? 'unavailable');
    }
  }

  /** A second tap while it is on its way changes nothing. */
  function tapped() {
    if (endWait) return undefined;
    again = false;
    return hear();
  }

  return { hear: tapped, drop };
}
