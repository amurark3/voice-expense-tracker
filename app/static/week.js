// This week: its seven days on the cover, and its entries on the pages. Last week waits folded below them.
import { byId, el, icon } from './dom.js';
import { dateName, dayName, paiseAmount, rupees } from './format.js';
import { fill, language, t } from './i18n.js';
import { categoryNode, nameNode } from './labels.js';
import { datesLang } from './languages.js';
import { teachFrom } from './lessons.js';
import { askForNames } from './names.js';
import { shiftDay, weekOf } from './sums.js';

export const LONG_AMOUNT = 9; // characters that need the wider amount column
let touched = new Set();
let reveal = false; // the touched entries still have to be brought into view
let isLastOpen = false; // whether last week has been unfolded

/** Marks the entries the last change touched, in the list as well as on the slip. */
export function markTouched(ids) {
  touched = new Set(ids);
  reveal = ids.length > 0;
}

const weekday = (date, width) => new Intl.DateTimeFormat(datesLang(language()), { timeZone: 'UTC', weekday: width }).format(new Date(date));

/** A bar for each day from Monday to Sunday, with the whole rupees above it. The list has them exactly. The highest one is red. */
function dayBar({ date, amount, part, future }, today) {
  const bar = el('i', { class: 'week-bar' });
  bar.style.setProperty('--part', part);
  return el('li', { class: `week-day${date === today ? ' now' : ''}${future ? ' future' : ''}${amount && part === 1 ? ' most' : ''}` },
    el('span', { class: 'unseen' }, `${weekday(date, 'long')}, ${paiseAmount(amount)}`),
    el('span', { class: 'week-plot', 'aria-hidden': 'true' },
      amount ? el('span', { class: 'week-amount' }, rupees(Math.round(amount / 100))) : null, bar),
    el('span', { class: 'week-name', 'aria-hidden': 'true' }, weekday(date, 'short')));
}

/** "7 – 13 December", or both months where a week crosses into the next. */
function weekName(monday) {
  const sunday = shiftDay(monday, 6);
  if (monday.slice(0, 7) !== sunday.slice(0, 7)) return `${dateName(monday)} – ${dateName(sunday)}`;
  const [, month, last] = sunday.split('-').map(Number);
  return fill('date_short', { day: `${Number(monday.slice(8))} – ${last}`, month: t(`month_${month}`) });
}

/** This week against the same days of the last one. */
function againstLast({ total, before }) {
  if (!before) return '';
  const change = Math.round((total - before) * 100) / 100;
  const key = change > 0 ? 'summary_more' : change < 0 ? 'summary_less' : 'summary_same';
  return fill(key, { amount: rupees(Math.abs(change)).slice(1) });
}

/** The weeks of this month under each other. One alone has nothing to stand against. */
function drawWeeks(week) {
  const weeks = week.weeks ?? [];
  const most = Math.max(...weeks.map(({ amount }) => amount), 1);
  byId('weeks').replaceChildren(...(weeks.length < 2 ? [] : [el('div', { class: 'month-card' },
    el('h3', {}, t('weeks_title')),
    el('ol', { class: 'week-rows' }, ...weeks.map(({ number, start, amount }, index) => {
      const isNow = index === weeks.length - 1;
      const bar = el('i', { class: 'week-row-bar', 'aria-hidden': 'true' }, el('i', {}));
      bar.style.setProperty('--part', amount / most);
      return el('li', { 'aria-current': isNow && 'date' },
        el('span', { class: 'split-name' }, el('b', {}, number ? fill('hpage_week', { n: number }) : t('period_last_week')), ' ',
          el('small', {}, isNow ? t('this_week') : weekName(start))), el('span', { class: 'amount' }, rupees(amount)), bar);
    })))]));
}

function drawCover(week, days) {
  const total = byId('total');
  total.textContent = rupees(week.total);
  total.style.setProperty('--digits', total.textContent.length);
  byId('week-than').textContent = againstLast(week);
  byId('week-dates').textContent = weekName(days[0].date);
  byId('week-days').replaceChildren(...days.map((one) => dayBar(one, week.today)));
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
  return el('div', { class: 'empty' }, el('h3', {}, t('first_title')),
    el('blockquote', {}, `“${t('first_example')}”`), el('p', {}, t('empty_list')));
}

const daysOf = (entries, today, onOpen) => [...new Set(entries.map((entry) => entry.date))]
  .map((date) => day(date, entries.filter((entry) => entry.date === date), today, onOpen));

/** Folded, so that the page is about this week. It opens by itself when a change went there. */
function lastWeek(entries, today, onOpen) {
  if (reveal && entries.some(({ id }) => touched.has(id))) isLastOpen = true;
  const node = el('details', { class: 'last-week month-card' },
    el('summary', {}, el('span', { class: 'last-name' }, icon('right'), el('span', {}, t('period_last_week'))),
      el('span', { class: 'amount' }, rupees(sumOf(entries)))),
    ...daysOf(entries, today, onOpen));
  node.open = isLastOpen;
  node.addEventListener('toggle', () => { isLastOpen = node.open; });
  return node;
}

export function drawWeek(week, onOpen) {
  const { days, thisWeek, lastWeek: before } = weekOf(week.entries, week.today);
  drawCover(week, days);
  drawWeeks(week);
  const pages = byId('pages');
  const focused = pages.contains(document.activeElement) ? document.activeElement.dataset.entry : null;
  const isFilled = thisWeek.length + before.length > 0;
  pages.classList.toggle('filled', isFilled);
  pages.replaceChildren(...(isFilled ? [
    el('div', { class: 'month-card' }, el('h3', {}, t('week_written')),
      ...(thisWeek.length ? daysOf(thisWeek, week.today, onOpen) : [el('p', { class: 'week-none' }, t('week_empty'))])),
    ...(before.length ? [lastWeek(before, week.today, onOpen)] : [])] : [el('div', { class: 'month-card' }, empty())]));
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
