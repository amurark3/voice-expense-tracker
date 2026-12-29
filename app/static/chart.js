// "Your days", a calendar whose colours show the spending, and "Where it went", a bar for each category.
import { tipText } from './charttip.js';
import { dayLine, dearest } from './dayline.js';
import { el } from './dom.js';
import { dateName, dayName, dayNumber, monthWord, paiseAmount, rupees } from './format.js';
import { fill, t } from './i18n.js';
import { categoryNode, phrase } from './labels.js';
import { calendar, weekStart } from './sums.js';

const KEYS = { ArrowLeft: -1, ArrowRight: 1, ArrowUp: -7, ArrowDown: 7, Home: -Infinity, End: Infinity };

const weekdays = () => t('mpage_weekdays').split(' ').map((name) => el('span', { class: 'weekday', 'aria-hidden': 'true' }, name));

function cell(day, { chosen, reachable, today }) {
  const number = el('span', {}, String(day.number));
  if (day.future) return el('span', { class: 'day-cell future', 'aria-hidden': 'true' }, number);
  return el('button', {
    type: 'button', class: day.date === today ? 'day-cell today' : 'day-cell', 'data-level': day.level, 'data-key': day.date,
    'aria-label': `${dayName(day.date, today)}, ${rupees(day.amount)}`, 'aria-pressed': String(day.date === chosen),
    'data-tip': tipText([[rupees(day.amount), dayName(day.date, today)]]), tabindex: day.date === reachable ? '0' : '-1',
  }, number);
}

/** What the colours mean, and which day has the most and why. The only day with spending is on the cover already. */
function dayNote({ days, peak }) {
  if (days.length < 2) return null;
  const values = peak && { day: dateName(peak.date), amount: paiseAmount(peak.amount), category: peak.category && categoryNode('bdi', peak.category) };
  return el('p', { class: 'chart-note' }, t('mpage_strong'), ...(peak ? [' ', ...phrase(peak.category ? 'mpage_peak_on' : 'mpage_peak', values)] : []));
}

/** The navy line: the chosen day, or the dearest one until there is one. */
function toldDay(found, day, amountOn) {
  const line = dayLine();
  const entries = found.entries.filter((entry) => entry.date === day);
  line.say({ title: dayName(day, found.today), amount: rupees(amountOn(found, day)), top: dearest(entries).top,
    note: amountOn(found, day) ? '' : t('nothing_on_day') });
  return line.node;
}

/** onChoose(day), or null to close the open one. */
export function dayCalendar(found, chosen, amountOn, onChoose) {
  const days = calendar(found);
  const open = days.filter((day) => !day.future);
  const options = { chosen, today: found.today, reachable: chosen ?? found.peak?.date ?? open.at(-1).date };
  const cells = days.map((day) => cell(day, options));
  cells[0].style.gridColumnStart = weekStart(found.month) + 1;
  const grid = el('div', { class: 'day-cells', role: 'group', 'aria-label': t('mpage_days') }, ...weekdays(), ...cells);
  grid.addEventListener('click', (event) => {
    const day = event.target.closest('button')?.dataset.key;
    if (day) onChoose(day === chosen ? null : day);
  });
  grid.addEventListener('keydown', (event) => {
    const from = open.findIndex((day) => day.date === event.target.dataset.key);
    if (!(event.key in KEYS) || from < 0) return;
    event.preventDefault();
    const next = open[Math.min(Math.max(from + KEYS[event.key], 0), open.length - 1)];
    for (const one of cells) if (one.tabIndex === 0) one.tabIndex = -1;
    const button = cells[next.number - 1];
    button.tabIndex = 0;
    button.focus();
  });
  return [el('h3', {}, t('mpage_days')), dayNote(found), grid, toldDay(found, options.reachable, amountOn)];
}

const thenName = ({ month, until }) => (until ? fill('mpage_until', { month: monthWord(month), day: dayNumber(until) }) : monthWord(month));

/** What rose and what fell the most, in one line. */
export function changeNote(against) {
  const parts = [['mpage_up', against?.rise], ['mpage_down', against?.fall]].filter(([, one]) => one)
    .flatMap(([key, { category, amount }]) => [...phrase(key, { category: categoryNode('bdi', category), amount: paiseAmount(amount) }), ' ']);
  return parts.length ? el('p', { class: 'chart-note' }, ...parts) : null;
}

export function categoryKeys(month, against) {
  if (!against) return null;
  return el('p', { class: 'chart-keys', 'aria-hidden': 'true' }, el('span', {}, el('i', { class: 'key-spent' }), monthWord(month)),
    el('span', {}, el('i', { class: 'key-then' }), thenName(against)));
}

/** A row for each category. The words say everything, the bar and its tick only show it. */
export function categoryBar(share, { month, against, chosen, onChoose }) {
  const bar = el('span', { class: 'split-bar', 'aria-hidden': 'true' }, el('i', { class: 'split-now' }), against && el('i', { class: 'split-then' }));
  bar.style.setProperty('--part', share.part);
  bar.style.setProperty('--before', share.thenPart);
  const before = against && [paiseAmount(share.then), thenName(against)];
  const row = el('button', {
    type: 'button', class: 'split-row', 'data-key': `category ${share.category}`, 'aria-pressed': String(share.category === chosen),
    'data-tip': before && tipText([[paiseAmount(share.amount), monthWord(month)], before]),
  },
  categoryNode('span', share.category, { class: 'split-name' }),
  el('span', { class: 'amount' }, paiseAmount(share.amount)),
  before && el('span', { class: 'unseen' }, `, ${before[1]}: ${before[0]}`), bar);
  row.addEventListener('click', () => onChoose(share.category === chosen ? null : share.category));
  return el('li', {}, row);
}
