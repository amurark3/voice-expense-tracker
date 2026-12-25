// "Hear my week": asks for the summary, and gives way when the user speaks instead.
import { getSummary, whenFree } from './api.js';
import { byId } from './dom.js';
import { t } from './i18n.js';
import { allowSound } from './sound.js';

const mp3 = (base64) => new Blob([Uint8Array.from(atob(base64), (c) => c.charCodeAt(0))], { type: 'audio/mpeg' });

function showLoading(loading) {
  byId('hear').disabled = loading;
  byId('hear').querySelector('span').textContent = t(loading ? 'mic_working' : 'hear_week');
}

/** onSummary({ text, sound }) or onSummary(null) for an empty week; onFailed(code). */
export function createSummary({ onSummary, onFailed }) {
  let turn = 0;

  function drop() {
    turn += 1;
    showLoading(false);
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
      onSummary(summary && { text: summary.text, sound: summary.audio && mp3(summary.audio) });
    } catch (error) {
      if (!isWanted()) return;
      onFailed(error.code ?? 'unavailable');
    }
    showLoading(false);
  }

  return { hear, drop };
}
