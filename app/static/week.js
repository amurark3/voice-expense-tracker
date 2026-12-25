// The cover (this week) and the pages (every entry of the last two weeks).
import { byId, el } from './dom.js';
import { categoryName, dayName, rupees } from './format.js';
import { t } from './i18n.js';

const TOP = 3;
const LONG_TOTAL = 11; // characters that no longer fit at full size
const LONG_AMOUNT = 9; // characters that need the wider amount column
let touched = new Set();

/** Marks the entries the last change touched, in the list as well as on the slip. */
export function markTouched(ids) {
  touched = new Set(ids);
}

function share(part) {
  const line = el('span', { class: 'share', 'aria-hidden': 'true' });
  line.style.width = `${Math.max(6, part * 100)}%`;
  return line;
}

function drawCover(week) {
  const total = byId('total');
  total.textContent = rupees(week.total);
  total.classList.toggle('long', total.textContent.length > LONG_TOTAL);
  const top = week.categories.slice(0, TOP);
  byId('categories').replaceChildren(...top.map(({ category, amount }) => el('li', {},
    el('span', {}, categoryName(category)), share(amount / top[0].amount),
    el('span', { class: 'amount' }, rupees(amount)))));
  byId('hear').hidden = week.categories.length === 0;
}

function row(entry, onOpen) {
  const node = el('button', {
    type: 'button', class: touched.has(entry.id) ? 'entry touched' : 'entry', 'data-entry': entry.id,
    'aria-haspopup': 'dialog',
  },
  el('span', { class: 'entry-words' },
    el('span', { class: 'item' }, entry.item), el('span', { class: 'category' }, categoryName(entry.category))),
  el('span', { class: 'amount' }, rupees(entry.amount)));
  node.addEventListener('click', () => onOpen(entry));
  return el('li', {}, node);
}

function day(date, entries, today, onOpen) {
  const paise = entries.reduce((sum, entry) => sum + Math.round(entry.amount * 100), 0);
  return el('section', { class: 'day' },
    el('div', { class: 'day-head' },
      el('h3', {}, dayName(date, today)), el('span', { class: 'amount' }, rupees(paise / 100))),
    el('ul', {}, ...entries.map((entry) => row(entry, onOpen))));
}

function empty() {
  return el('div', { class: 'empty' }, el('h2', {}, t('first_title')),
    el('blockquote', {}, `“${t('first_example')}”`), el('p', {}, t('empty_list')));
}

export function drawWeek(week, onOpen) {
  drawCover(week);
  const pages = byId('pages');
  const focused = pages.contains(document.activeElement) ? document.activeElement.dataset.entry : null;
  const dates = [...new Set(week.entries.map((entry) => entry.date))];
  pages.classList.toggle('filled', dates.length > 0);
  pages.replaceChildren(...(dates.length ? dates.map((date) =>
    day(date, week.entries.filter((entry) => entry.date === date), week.today, onOpen)) : [empty()]));
  const amounts = [...pages.querySelectorAll('.amount')];
  pages.classList.toggle('wide', amounts.some((amount) => amount.textContent.length > LONG_AMOUNT));
  if (focused) focusEntry(focused);
}

export function focusEntry(id) {
  (byId('pages').querySelector(`[data-entry="${id}"]`) ?? byId('mic')).focus({ preventScroll: true });
}
