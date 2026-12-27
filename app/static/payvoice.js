import { send } from './api.js';
import { byId, icon } from './dom.js';
import { t } from './i18n.js';
import { createRecorder, NoMicrophone } from './recorder.js';

// The name is dictated separately. No amount, merchant or message goes with the audio.
export function dictation(mic, item, add, status, onHeard) {
  const news = byId('pay-sheet').querySelector('[data-news]'); // For screen readers: the button itself changes too.
  let state = 'ready';
  const recorder = createRecorder({ onLevel() {}, onSecond() {}, onFull: finish,
    onLost: () => paint('ready', 'err_bad_audio') });

  function paint(next, error) {
    if (state === 'closed') return;
    state = next;
    mic.disabled = next === 'working';
    item.readOnly = add.disabled = next !== 'ready';
    const listening = next === 'listening';
    mic.replaceChildren(icon(listening ? 'stop' : 'mic'), t(next === 'ready' ? 'pay_say' : 'mic_' + next));
    status.textContent = error ? t(error) : '';
    news.textContent = next === 'ready' ? '' : t(`mic_${next}`);
  }

  async function finish() {
    if (state !== 'listening') return;
    paint('working');
    try {
      const clip = await recorder.stop();
      if (state === 'closed') return;
      if (!clip || clip.seconds < 0.7) return paint('ready', 'mic_too_short');
      const form = new FormData();
      form.append('audio', clip.audio, 'recording');
      const heard = await send('/pay/name', { method: 'POST', form });
      if (state === 'closed') return;
      item.value = heard.item;
      onHeard();
      paint('ready');
      add.focus();
    } catch (error) {
      paint('ready', 'err_' + (error.code ?? 'bad_audio'));
    }
  }

  mic.addEventListener('click', async () => {
    if (state === 'listening') return finish();
    if (state !== 'ready') return;
    paint('working');
    try {
      await recorder.start();
      if (state === 'closed') recorder.drop();
      else paint('listening');
    } catch (error) {
      paint('ready', error instanceof NoMicrophone ? 'mic_help_body' : 'err_bad_audio');
    }
  });
  paint('ready');
  /** paused: only out of sight, as when the phone is locked. What was typed stays. */
  return paused => {
    if (paused && state !== 'listening') return;
    if (paused) paint('ready');
    else state = 'closed';
    recorder.drop();
  };
}
