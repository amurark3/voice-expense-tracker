import { byId } from './dom.js';
import { language } from './i18n.js';
import { LANGUAGES } from './languages.js';

export function markMenu(view) {
  byId('book').dataset.view = view;
  for (const item of byId('menu').querySelectorAll('.menu-entry')) {
    if (item.id === 'menu-' + view) item.setAttribute('aria-current', 'page');
    else item.removeAttribute('aria-current');
  }
}

export function drawMenu() {
  byId('menu-language-name').textContent = LANGUAGES.find(({ code }) => code === language()).name;
}

// The list lives in index.html. Entries can reuse a control with data-trigger, or have their own tap handler.
export function connectMenu(close, choices) {
  for (const item of byId('menu').querySelectorAll('.menu-entry')) {
    const job = choices[item.id.replace(/^menu-/, '')];
    item.addEventListener('click', () => {
      close(job);
      // File pickers need the original tap, before the history event.
      if (item.dataset.trigger) byId(item.dataset.trigger).click();
    }, true);
  }
}
