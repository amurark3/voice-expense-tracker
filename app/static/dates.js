// Every date is written and typed as DD/MM/YYYY. A browser's own date field follows the computer's language, which often puts the month first.
import { el, icon } from './dom.js';
import { readDate, writtenDate } from './format.js';
import { t } from './i18n.js';

const native = () => Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, 'value');

/** The field stays the same for the rest of the app: its value is still 2026-12-25, or empty. */
function upgrade(field) {
  const shown = native();
  const start = field.value;
  const had = document.activeElement === field;
  // The browser's calendar, over the picture, and on a touch screen over the whole field.
  const calendar = el('input', { type: 'date', class: 'calendar', tabindex: -1, 'aria-hidden': 'true', 'data-calendar': true });
  const read = () => readDate(shown.get.call(field));
  const write = (day) => { shown.set.call(field, day ? writtenDate(day) : ''); check(); };
  function check() {
    const text = shown.get.call(field).trim();
    field.setCustomValidity(text && (!read() || (field.max && read() > field.max)) ? t('err_invalid') : '');
  }

  field.type = 'text';
  for (const [name, value] of Object.entries({ inputmode: 'numeric', placeholder: 'DD/MM/YYYY', maxlength: 10, autocomplete: 'off' })) field.setAttribute(name, value);
  Object.defineProperty(field, 'value', { get: read, set: write, configurable: true });
  const box = el('span', { class: 'date-box' });
  field.replaceWith(box);
  box.append(field, icon('calendar'), calendar);
  write(start);
  if (had) field.focus();

  field.addEventListener('input', ({ inputType = '' }) => {
    const text = shown.get.call(field);
    // The strokes appear by themselves, but not while something is being deleted or changed in the middle.
    if (!inputType.startsWith('delete') && field.selectionStart === text.length && /^(\p{Nd}{2}|\p{Nd}{1,2}\/\p{Nd}{2})$/u.test(text)) shown.set.call(field, text + '/');
    check();
  });
  field.addEventListener('change', () => { if (read()) write(read()); });

  const ready = () => {
    calendar.max = field.max;
    calendar.value = read();
  };
  calendar.addEventListener('pointerdown', ready);
  calendar.addEventListener('click', () => {
    try { calendar.showPicker(); } catch { /* It opens by itself, or the date is typed. */ }
  });
  for (const name of ['input', 'change']) {
    calendar.addEventListener(name, (event) => {
      event.stopPropagation();
      write(calendar.value);
      field.dispatchEvent(new Event(name, { bubbles: true }));
    });
  }
}

const upgradeIn = (root) => root.querySelectorAll('input[type="date"]:not([data-calendar])').forEach(upgrade);

/** Forms are drawn when they are needed, so every new date field is found as it appears. */
export function writeDates() {
  upgradeIn(document);
  new MutationObserver((changes) => {
    for (const { addedNodes } of changes) for (const node of addedNodes) if (node.isConnected && node.querySelectorAll) upgradeIn(node);
  }).observe(document.body, { childList: true, subtree: true });
}
