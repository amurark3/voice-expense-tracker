// "Hear my week": asks for the summary, and gives way when the user speaks instead.
import { getSummary, getSummarySound, whenFree } from './api.js';
import { byId } from './dom.js';
import { t } from './i18n.js';
import { allowSound } from './sound.js';

// While the voice is made, which can take half a minute. A clip made earlier arrives before the first line.
export const WAITING = [[400, 'story_wait_1'], [5000, 'story_wait_2'], [12000, 'story_wait_3']];

function showLoading(loading) {
  byId('hear').disabled = loading;
  byId('hear').querySelector('span').textContent = t(loading ? 'mic_working' : 'hear_week');
}

/** onSummary({ text, getSound }) at once, or onSummary(null) for an empty week; onFailed(code). */
export function createSummary({ onSummary, onFailed }) {
  let turn = 0;
  let again = false;

  function drop() {
    turn += 1;
    showLoading(false);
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
    showLoading(true);
    try {
      const summary = await whenFree(getSummary, isWanted);
      if (!isWanted()) return;
      onSummary(summary && { text: summary.text, getSound: (wanted) => getSound(summary.id, wanted) });
    } catch (error) {
      if (!isWanted()) return;
      onFailed(error.code ?? 'unavailable');
    }
    showLoading(false);
  }

  return { hear: () => { again = false; return hear(); }, drop };
}
