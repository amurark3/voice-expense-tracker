// The two charts of the month: a column for every day, and a bar for every category.
import { el } from './dom.js';
import { dayName, rupees } from './format.js';
import { fill, t } from './i18n.js';
import { categoryNode } from './labels.js';
import { marks } from './sums.js';

const SCRUB = 8; // px sideways before a finger is choosing days rather than tapping
const EDGE = 4; // days from either end where a centred label could leave the page
const KEYS = { ArrowLeft: -1, ArrowRight: 1, ArrowUp: -7, ArrowDown: 7, Home: -Infinity, End: Infinity };

const said = (day, today) => `${dayName(day.date, today)}, ${rupees(day.amount)}`;

function capLabel(highest, length) {
  const side = highest.number <= EDGE ? 'start' : highest.number > length - EDGE ? 'end' : 'middle';
  const label = el('span', { class: `day-cap ${side}`, 'aria-hidden': 'true' }, rupees(highest.amount));
  label.style.setProperty('--at', (highest.number - 0.5) / length);
  return label;
}

function slot(day, { chosen, reachable, marked, today }) {
  const mark = marked.has(day.number) ? el('span', { class: 'day-mark', 'aria-hidden': 'true' }, String(day.number)) : null;
  if (day.future) return el('span', { class: 'day-slot future' }, mark);
  const column = day.amount ? el('span', { class: 'day-column' }) : null;
  if (column) column.style.setProperty('--part', day.part);
  return el('button', {
    type: 'button', class: 'day-slot', 'data-key': day.date, 'aria-label': said(day, today), title: said(day, today),
    'aria-pressed': String(day.date === chosen), tabindex: day.date === reachable ? '0' : '-1',
  }, column, mark);
}

/** Days are narrower than a finger, so sliding along the columns and the arrow keys choose them as well. */
export function createDayChart(place, onChoose) {
  let days = [];
  let start = null; // where a finger went down
  let current = null;

  const open = () => days.filter((day) => !day.future);

  function choose(day) {
    if (day && day.date !== current) onChoose(day.date);
  }

  function dayAt(x) {
    const box = place.getBoundingClientRect();
    const index = Math.floor(((x - box.left) / box.width) * days.length);
    return open()[Math.min(Math.max(index, 0), open().length - 1)];
  }

  place.addEventListener('click', (event) => {
    const date = event.target.closest('button')?.dataset.key;
    if (date) onChoose(date === current ? null : date);
  });
  place.addEventListener('pointerdown', (event) => { start = event.clientX; });
  place.addEventListener('pointermove', (event) => {
    if (!event.buttons) start = null; // a mouse that was released outside the chart
    if (start === null || (!place.hasPointerCapture(event.pointerId) && Math.abs(event.clientX - start) < SCRUB)) return;
    place.setPointerCapture(event.pointerId);
    choose(dayAt(event.clientX));
  });
  for (const end of ['pointerup', 'pointercancel']) place.addEventListener(end, () => { start = null; });
  place.addEventListener('keydown', (event) => {
    const step = KEYS[event.key];
    const from = open().findIndex((day) => day.date === event.target.dataset.key);
    if (step === undefined || from < 0) return;
    event.preventDefault();
    const next = open()[Math.min(Math.max(from + step, 0), open().length - 1)];
    place.querySelector(`[data-key="${next.date}"]`).focus();
    choose(next);
  });

  return function draw(columns, chosen, today) {
    days = columns;
    current = chosen;
    const highest = columns.find((day) => day.part === 1);
    const picked = columns.find((day) => day.date === chosen);
    const near = picked && highest && Math.abs(picked.number - highest.number) <= 1;
    const important = [picked, near ? null : highest].filter(Boolean).map((day) => day.number);
    const options = {
      chosen, today, marked: new Set(marks(columns.length, important)),
      reachable: chosen ?? highest?.date ?? open().at(-1)?.date,
    };
    place.style.setProperty('--days', columns.length);
    place.setAttribute('aria-label', highest
      ? `${t('by_day')}. ${fill('most_on_day', { day: dayName(highest.date, today), amount: rupees(highest.amount) })}`
      : t('by_day'));
    place.replaceChildren(...columns.map((day) => slot(day, options)), ...(highest ? [capLabel(highest, columns.length)] : []));
  };
}

/** A row for each category. The words say everything, the bar only shows it. */
export function categoryBar(share, chosen, onChoose) {
  const bar = el('span', { class: 'split-bar', 'aria-hidden': 'true' });
  bar.style.setProperty('--part', share.part);
  const row = el('button', {
    type: 'button', class: 'split-row', 'data-key': `category ${share.category}`,
    'aria-pressed': String(share.category === chosen),
  },
  categoryNode('span', share.category, { class: 'split-name' }),
  el('span', { class: 'amount' }, rupees(share.amount)),
  el('span', { class: 'split-percent' }, share.percent), bar);
  row.addEventListener('click', () => onChoose(share.category === chosen ? null : share.category));
  return el('li', {}, row);
}
