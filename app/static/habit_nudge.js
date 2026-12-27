import { send } from './api.js';
import { el } from './dom.js';
import { t } from './i18n.js';
import { waitAt } from './loader.js';

const seen = new Set();
let refresh, changing = false, muted = false;
export function setupNudges(reload, enabled) {
  refresh = reload;
  muted = !enabled;
}

export function reminder(enabled, id) {
  const button = el('button', { id, class: 'pot-link', type: 'button' }, t(enabled ? 'hpage_mute' : 'hpage_remind'));
  button.addEventListener('click', async () => {
    if (changing) return;
    changing = true;
    const end = waitAt(button);
    try {
      await send('/habits', { method: 'PATCH', json: { nudges: !enabled } });
      muted = enabled;
      for (const note of document.querySelectorAll('.habit-nudge')) note.remove();
      await refresh();
    } catch {
      button.textContent = t('retry') + ' · ' + t(enabled ? 'hpage_mute' : 'hpage_remind');
    } finally { changing = false; end(); }
  });
  return button;
}

export function nudge(value, id) {
  if (!value || muted) return null;
  if (!seen.has(value.id)) {
    seen.add(value.id);
    send('/habits/nudges/' + encodeURIComponent(value.id) + '/seen', { method: 'POST' })
      .catch(() => seen.delete(value.id));
  }
  return el('aside', { class: 'habit-nudge', role: 'status' },
    el('p', { dir: 'auto' }, value.text), reminder(true, id));
}
