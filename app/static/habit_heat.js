// Four weeks as coloured days. One of them is always chosen, and the navy line below tells what was bought on it.
import { dayLine } from './dayline.js';
import { el } from './dom.js';
import { box, dateName, rupees, weekday, words } from './habit_charts.js';
import { t } from './i18n.js';
import { shiftDay } from './sums.js';

const KEYS = { ArrowLeft: -1, ArrowRight: 1, ArrowUp: -7, ArrowDown: 7, Home: -Infinity, End: Infinity };

/** The root of its part of the dearest day, so that one large bill does not leave every other day pale. */
const shade = (amount, most) => Math.round(100 * Math.sqrt(most ? amount / most : 0));

function cell(amount, date, i, most) {
  const node = el('button', { type: 'button', id: 'habit-day-' + i, class: 'habit-cell',
    'aria-label': [weekday(date), dateName(date), rupees(amount)].join(', ') });
  node.style.setProperty('--shade', shade(amount, most) + '%');
  return node;
}

/** first: which day is chosen. onChoose(date) lets the page remember it. bought(date): { total, top } or null while it is not known. */
export function heatmap({ grid, grid_from: from, weekday: costly }, chosen, { bought, onChoose }) {
  const most = Math.max(...grid);
  const dates = grid.map((_, i) => shiftDay(from, i));
  const cells = grid.map((amount, i) => cell(amount, dates[i], i, most));
  const line = dayLine();
  let at = dates.indexOf(chosen);
  if (at < 0) at = grid.indexOf(most);

  function choose(i) {
    at = i;
    cells.forEach((node, n) => {
      node.setAttribute('aria-pressed', String(n === i));
      node.setAttribute('tabindex', n === i ? '0' : '-1');
    });
    const day = bought(dates[i]);
    line.say({ title: weekday(dates[i]) + ', ' + dateName(dates[i]), amount: rupees(day?.total ?? grid[i]), top: day?.top,
      note: day?.total || grid[i] ? '' : t('nothing_on_day') });
  }
  cells.forEach((node, i) => {
    node.addEventListener('click', () => { choose(i); onChoose(dates[i]); });
    node.addEventListener('keydown', event => {
      if (!(event.key in KEYS)) return;
      event.preventDefault();
      const next = Math.min(cells.length - 1, Math.max(0, i + KEYS[event.key]));
      choose(next);
      onChoose(dates[next]);
      cells[next].focus();
    });
  });
  choose(at);
  const heading = costly ? words('costly', { day: weekday(shiftDay('2024-01-01', costly - 1)) }) : t('by_day');
  const names = dates.slice(0, 7).map(date => el('span', { 'aria-hidden': 'true' }, weekday(date, 'narrow')));
  return box('habit-card habit-days', box('card-head', el('h3', {}, heading), el('small', {}, words('tap'))),
    el('div', { class: 'habit-heat', role: 'group', 'aria-label': heading }, ...names, ...cells), line.node,
    el('small', {}, t('mpage_strong')));
}
