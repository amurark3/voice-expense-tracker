import { byId } from './dom.js';
import { language } from './i18n.js';
import { LANGUAGES } from './languages.js';

const VIEWS = ['goals', 'week', 'month', 'savings', 'chat'];

export function markMenu(view) {
  byId('book').dataset.view = view;
  for (const one of VIEWS) {
    if (one === view) byId(`menu-${one}`).setAttribute('aria-current', 'page');
    else byId(`menu-${one}`).removeAttribute('aria-current');
  }
}

export function drawMenu() {
  byId('menu-language-name').textContent = LANGUAGES.find(({ code }) => code === language()).name;
}

export function connectMenu(close, choices) {
  for (const [name, job] of Object.entries(choices)) {
    byId(`menu-${name}`).addEventListener('click', () => close(job));
  }
  // File pickers need the original tap. Close before the existing handlers run.
  for (const id of ['open-statement', 'open-add', 'menu-bill']) {
    byId(id).addEventListener('click', () => close(), true);
  }
  byId('menu-bill').addEventListener('click', () => byId('open-bill').click());
}
