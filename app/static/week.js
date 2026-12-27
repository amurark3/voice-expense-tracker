// The cover (this week) and the pages (every entry of the last two weeks).
import { byId, el, icon } from './dom.js';
import { dayName, rupees } from './format.js';
import { t } from './i18n.js';
import { categoryNode, nameNode } from './labels.js';
import { teachFrom } from './lessons.js';
import { askForNames } from './names.js';

const TOP = 5; // a phone has room for three of them, see style.css
export const LONG_AMOUNT = 9; // characters that need the wider amount column
let touched = new Set();
let reveal = false; // the touched entries still have to be brought into view

/** Marks the entries the last change touched, in the list as well as on the slip. */
export function markTouched(ids) {
  touched = new Set(ids);
  reveal = ids.length > 0;
}

function share(part) {
  const line = el('span', { class: 'share', 'aria-hidden': 'true' });
  line.style.width = `${Math.max(6, part * 100)}%`;
  return line;
}

function drawCover(week) {
  const total = byId('total');
  total.textContent = rupees(week.total);
  total.style.setProperty('--digits', total.textContent.length);
  const top = week.categories.slice(0, TOP);
  byId('categories').replaceChildren(...top.map(({ category, amount }) => el('li', {},
    categoryNode('span', category), share(amount / top[0].amount),
    el('span', { class: 'amount' }, rupees(amount)))));
  byId('hear').hidden = week.categories.length === 0;
}

/** Scrolls just enough for the first touched entry to be seen above the dock. */
function revealTouched() {
  const row = byId('pages').querySelector('.touched');
  if (!reveal || !row || byId("pages").hidden) return;
  reveal = false;
  const calm = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
  // The dock has its new height only after the next layout.
  requestAnimationFrame(() => {
    const box = row.getBoundingClientRect();
    const dock = byId('dock').getBoundingClientRect();
    // On a big screen, or a phone held sideways, the dock stands beside the list and covers none of it.
    const isBeside = dock.right <= box.left || dock.left >= box.right;
    const hidden = box.bottom - (isBeside ? window.innerHeight : dock.top);
    if (hidden > 0) window.scrollBy({ top: hidden + 12, behavior: calm ? 'auto' : 'smooth' });
  });
}

export function row(entry, onOpen) {
  const node = el('button', {
    type: 'button', class: touched.has(entry.id) ? 'entry touched' : 'entry', 'data-entry': entry.id,
    'aria-haspopup': 'dialog',
  },
  el('span', { class: 'entry-words' },
    nameNode('span', entry.item, { class: 'item' }), categoryNode('span', entry.category, { class: 'category' })),
  el('span', { class: 'amount' }, rupees(entry.amount)));
  node.addEventListener('click', () => onOpen(entry));
  return el('li', {}, node);
}

const sumOf = (entries) => entries.reduce((sum, entry) => sum + Math.round(entry.amount * 100), 0) / 100;

/** amount: what the day came to, when the entries are not all of it. */
export function day(date, entries, today, onOpen, amount = sumOf(entries)) {
  return el('section', { class: 'day' },
    el('div', { class: 'day-head' },
      el('h3', {}, dayName(date, today)), el('span', { class: 'amount' }, rupees(amount))),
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
  teachFrom(week.entries, week.today);
  revealTouched();
  askForNames();
}

/** Until the list has arrived. */
export function drawWaiting() {
  byId('pages').replaceChildren(el('p', { class: 'empty waiting' }, icon('ring'), t('mic_working')));
}

export function focusEntry(id) {
  (byId('pages').querySelector(`[data-entry="${id}"]`) ?? byId('mic')).focus({ preventScroll: true });
}
