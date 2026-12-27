// "Your months": a column for each month of the book, and a line on the same scale at the height of what came in.
import { tipText } from './charttip.js';
import { el } from './dom.js';
import { monthName, paiseAmount } from './format.js';
import { t } from './i18n.js';

const NEAR = 0.18; // of the plot: the height of an amount. A line that close above a column goes below its amount

const shortName = (month) => t('mpage_months_short').split(' ')[Number(month.slice(5)) - 1];

function mark(style, part) {
  const node = el('span', { class: style });
  node.style.setProperty('--part', part);
  return node;
}

function column({ month, spent, income }, { open, peak, onOpen }) {
  const lines = [spent && [paiseAmount(spent), t('money_out')], income && [paiseAmount(income), t('money_in')]].filter(Boolean);
  const said = lines.length ? lines.map(([amount, about]) => `${about} ${amount}`) : [t('nothing_that_month')];
  const isClose = income > spent && (income - spent) / peak < NEAR;
  const node = el('button', {
    type: 'button', class: 'month-column', 'data-key': `month ${month}`, 'aria-current': month === open && 'true',
    'aria-label': [monthName(month), ...said].join(', '), 'data-tip': tipText(lines.length ? lines : [[t('nothing_that_month')]]),
  },
  el('span', { class: 'month-plot', 'aria-hidden': 'true' },
    spent ? mark('spent-column', spent / peak) : null,
    income ? mark('came-line', income / peak) : null,
    spent ? mark('column-amount', (isClose ? income : spent) / peak) : null),
  el('span', { class: 'column-name', 'aria-hidden': 'true' }, shortName(month)));
  node.querySelector('.column-amount')?.append(paiseAmount(spent));
  node.addEventListener('click', () => { if (month !== open) onOpen(month); });
  return el('li', { 'data-spent': spent }, node);
}

/** The amount of the open month comes first, then the highest ones. An amount without room is left to the tip. */
function placeAmounts(list) {
  const { left: start, width } = list.getBoundingClientRect();
  if (!width) return;
  // With very large letters the months lie wider than the card, and the open one is brought into sight.
  if (list.scrollWidth > list.clientWidth) list.scrollLeft = list.querySelector('[aria-current]').parentNode.offsetLeft;
  const edges = { left: start - list.scrollLeft, right: start - list.scrollLeft + list.scrollWidth };
  const items = [...list.children].filter((item) => item.querySelector('.column-amount')).sort((a, b) =>
    Boolean(b.querySelector('[aria-current]')) - Boolean(a.querySelector('[aria-current]')) || b.dataset.spent - a.dataset.spent);
  const taken = [];
  for (const item of items) {
    const label = item.querySelector('.column-amount');
    label.style.setProperty('--shift', '0px');
    const box = label.getBoundingClientRect();
    const shift = Math.max(edges.left - box.left, Math.min(0, edges.right - box.right));
    const [left, right] = [box.left + shift, box.right + shift];
    const isFree = taken.every((one) => right + 4 < one.left || left - 4 > one.right || box.bottom < one.top || box.top > one.bottom);
    label.style.setProperty('--shift', `${shift}px`);
    label.classList.toggle('no-room', !isFree);
    if (isFree) taken.push({ left, right, top: box.top, bottom: box.bottom });
  }
}

const sizes = new ResizeObserver((all) => all.forEach(({ target }) => placeAmounts(target)));

const keyTo = (style, words) => el('span', {}, el('i', { class: style, 'aria-hidden': 'true' }), words);

/** Nothing to set beside each other before there are two months. */
export function monthBars({ month, money: { months } }, onOpen) {
  sizes.disconnect();
  if (months.length < 2) return [];
  const peak = Math.max(1, ...months.flatMap(({ spent, income }) => [spent, income]));
  const hasIncome = months.some(({ income }) => income);
  const list = el('ul', { class: 'month-columns' }, ...months.map((one) => column(one, { open: month, peak, onOpen })));
  list.style.setProperty('--count', months.length);
  sizes.observe(list);
  return [el('h3', {}, t('mpage_title')), el('p', { class: 'chart-note' }, t('mpage_hint')), list,
    hasIncome ? el('p', { class: 'chart-keys' }, keyTo('key-spent', t('money_out')), keyTo('key-came', t('money_in')),
      months.some(({ spent, income }) => income > spent) ? el('span', {}, t('mpage_gap')) : null) : null];
}
