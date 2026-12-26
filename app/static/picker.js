// Language changes in settings take effect immediately.
import { byId, el } from './dom.js';
import { language } from './i18n.js';
import { htmlLang, LANGUAGES } from './languages.js';

export function drawLanguages(listId, onPick) {
  byId(listId).replaceChildren(...LANGUAGES.map(({ code, name, tagline }) => {
    const choice = el('button', {
      type: 'button', class: 'language', lang: htmlLang(code), 'aria-pressed': String(code === language()),
    }, el('span', { class: 'name' }, name), el('span', { class: 'meaning' }, tagline));
    choice.addEventListener('click', () => onPick(code, choice));
    return el('li', {}, choice);
  }));
}

/** Not "disabled", which would take the focus away from the one that was tapped. */
export function lockLanguages(listId, locked) {
  if (listId === 'picker-list') {
    byId(listId).disabled = locked;
    return;
  }
  for (const choice of byId(listId).querySelectorAll('button')) {
    if (locked) choice.setAttribute('aria-disabled', 'true');
    else choice.removeAttribute('aria-disabled');
  }
}
