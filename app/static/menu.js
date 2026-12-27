// The menu bar: where one can go, where one is, and which language the page speaks.
import { byId } from './dom.js';
import { language } from './i18n.js';
import { LANGUAGES } from './languages.js';

const VIEWS = ['week', 'month', 'savings', 'chat'];

export function markMenu(view) {
  byId('book').dataset.view = view;
  for (const one of VIEWS) {
    if (one === view) byId(`menu-${one}`).setAttribute('aria-current', 'page');
    else byId(`menu-${one}`).removeAttribute('aria-current');
  }
}

/** The language is named in its own script, for whoever opened one they cannot read. */
export function drawMenu() {
  byId('menu-language-name').textContent = LANGUAGES.find(({ code }) => code === language()).name;
}

export function connectMenu({ onWeek, onMonth, onSavings, onChat, onLanguage }) {
  byId('menu-week').addEventListener('click', onWeek);
  byId('menu-month').addEventListener('click', onMonth);
  byId('menu-savings').addEventListener('click', onSavings);
  byId('menu-chat').addEventListener('click', onChat);
  byId('menu-language').addEventListener('click', onLanguage);
}
