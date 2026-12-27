// The same player as the mic and the week. Keep the button in place while loading.
import { send } from './api.js';
import { button, el, icon } from './dom.js';
import { t } from './i18n.js';
import { micState } from './mic.js';
import { allowSound, hush, readTurn } from './sound.js';

let current = null;

export function stopReading() {
  if (current) hush();
}

function draw(node, state) {
  const active = state !== 'idle';
  node.setAttribute('aria-pressed', String(active));
  node.setAttribute('aria-busy', String(state === 'loading'));
  const picture = state === 'loading' ? 'ring' : active ? 'stop' : 'play';
  node.replaceChildren(icon(picture), el('span', {}, t(active ? 'stop' : 'convo_read')));
}

function toggle(id, node) {
  if (current?.id === id) return stopReading();
  if (['listening', 'working'].includes(micState())) return;
  allowSound();
  const session = { id, node };
  readTurn(async () => {
    try {
      return await send('/chat/' + id + '/speech', { method: 'POST' });
    } catch (error) {
      if (session === current) {
        document.getElementById('chat-error').textContent = t(`err_${error.code ?? 'unavailable'}`);
      }
      throw error;
    }
  }, state => {
    session.state = state;
    current = state === 'idle' ? null : session;
    draw(session.node, state);
  });
}

export function voiceButton(id) {
  const node = button({ key: 'read', label: t('convo_read'), onClick: () => toggle(id, node) });
  if (current?.id === id) current.node = node;
  draw(node, current?.id === id ? current.state : 'idle');
  return node;
}
