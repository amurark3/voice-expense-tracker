// The list of languages, used on the first visit and in settings.
import { byId, el } from './dom.js';
import { language } from './i18n.js';
import { htmlLang, LANGUAGES } from './languages.js';

export function drawLanguages(listId, onPick) {
  byId(listId).replaceChildren(...LANGUAGES.map(({ code, name, tagline }) => {
    const choice = el('button', {
      type: 'button', class: 'language', lang: htmlLang(code), 'aria-pressed': String(code === language()),
    }, el('span', { class: 'name' }, name), el('span', { class: 'meaning' }, tagline));
    choice.addEventListener('click', () => onPick(code));
    return el('li', {}, choice);
  }));
}

export function lockLanguages(listId, locked) {
  for (const choice of byId(listId).querySelectorAll('button')) choice.disabled = locked;
}
