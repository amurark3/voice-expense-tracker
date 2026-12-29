// Same player and Play/Stop behaviour as a slip, but the button belongs inside the open dialog.
import { send, whenFree } from './api.js';
import { byId, icon } from './dom.js';
import { t } from './i18n.js';
import { allowSound, hush, say, soundAction } from './sound.js';

let active = false;
export const unlock = allowSound;

function draw() {
  const button = byId('buy-play');
  const [action] = soundAction();
  button.hidden = !action;
  if (!action) return;
  button.setAttribute('aria-label', t(action.label));
  button.setAttribute('aria-disabled', String(Boolean(action.busy)));
  button.replaceChildren(icon(action.busy ? 'ring' : action.picture));
  button.onclick = action.onClick;
}

export function stopVoice() {
  if (active) hush();
  active = false;
}

/** Only a button to hear it. */
export function offer(order, answer, stale) {
  const button = byId('buy-play');
  button.hidden = false;
  button.setAttribute('aria-label', t('play'));
  button.setAttribute('aria-disabled', 'false');
  button.replaceChildren(icon('play'));
  button.onclick = () => readOut(order, answer, stale);
}

export function readOut(order, answer, stale) {
  active = true;
  const path = `/goal/check/speech?id=${encodeURIComponent(answer.id)}`;
  say(async (wanted) => {
    try {
      return await whenFree(() => send(path, { method: 'POST', json: order }), wanted);
    } catch (error) {
      if (error.code === 'not_found' && wanted()) stale();
      throw error;
    }
  }, [], null, draw);
}
