// Keep all figures in normal text flow. Only the marks themselves are decorative.
import { byId, el } from './dom.js';
import { dateName, rupees } from './format.js';
import { categoryNode } from './labels.js';
import { fill, language, t } from './i18n.js';
import { htmlLang } from './languages.js';
import { shiftDay } from './sums.js';

export const words = (key, values = {}) => fill('hpage_' + key, values);
export const box = (style, ...parts) => el('div', { class: style }, ...parts);
const bold = value => el('strong', {}, value);
const mark = (style, fraction) => {
  const node = el('i', { class: style, 'aria-hidden': 'true' });
  node.style.setProperty('--part', Math.min(1, Math.max(0, fraction || 0)));
  return node;
};
const pair = (label, amount) => box('habit-pair', el('span', {}, label), bold(rupees(amount)));
const weekday = (date, width = 'long') => new Intl.DateTimeFormat(htmlLang(language()),
  { timeZone: 'UTC', weekday: width }).format(new Date(date));

function bars(values, labels) {
  const peak = Math.max(...values);
  const wide = values.some(n => rupees(n).length > 7) || labels;
  return el('ol', { class: 'habit-bars' + (wide ? ' across' : '') }, ...values.map((amount, i) =>
    el('li', {}, labels ? el('span', {}, labels[i]) : el('span', {},
      el('span', { class: 'unseen' }, words('week', { n: i + 1 })),
      el('span', { 'aria-hidden': 'true' }, String(i + 1))), mark('habit-bar', amount / peak),
      bold(rupees(amount)))));
}

export function habitChart(finding) {
  const { weeks, usual, weekday: day } = finding;
  if (weeks?.length) return bars(weeks);
  if (usual && day) return bars([usual.other, usual.day],
    [words('other'), weekday(shiftDay('2024-01-01', day - 1))]);
  return pair(fill('answer_count', { count: finding.count }), finding.total);
}

export function categories(rows) {
  const peak = Math.max(...rows.map(row => row.amount));
  return el('ul', { class: 'habit-categories' }, ...rows.map(({ category, amount, keep }) => {
    const whole = mark('habit-whole', amount / peak);
    whole.append(mark('habit-keep', keep / amount));
    return el('li', {}, pair(categoryNode('span', category), amount), whole,
      keep ? el('small', {}, words('keep', { amount: rupees(keep) })) : null);
  }));
}

export function calendar({ grid, grid_from: first, weekday: day }) {
  const peak = Math.max(...grid);
  const labels = grid.slice(0, 7).map((_, i) =>
    el('span', { 'aria-hidden': 'true' }, weekday(shiftDay(first, i), 'narrow')));
  const days = grid.map((amount, i) => {
    const date = shiftDay(first, i);
    const detail = [weekday(date), dateName(date), rupees(amount)].join(' · ');
    return el('div', { title: detail }, mark('habit-cell', amount / peak), el('span', { class: 'unseen' }, detail));
  });
  return box('habit-card', el('h3', {}, day ? words('costly', { day: weekday(shiftDay('2024-01-01', day - 1)) }) : t('by_day')),
    box('habit-grid', ...labels, ...days), el('small', {}, words('grid')));
}

const signs = { clear: '✓', bought: '×', empty: '·', ahead: '–' };
export function tryChart(trial) {
  const days = trial.days.map(({ date, state }) => el('li', { title: dateName(date) + ' · ' + words(state) },
    el('span', { class: 'unseen' }, weekday(date), ' ', dateName(date), ' · ', words(state)),
    el('span', { 'aria-hidden': 'true' }, weekday(date, 'narrow')),
    el('b', { class: 'habit-dot ' + state, 'aria-hidden': 'true' }, signs[state])));
  const legend = [...new Set(trial.days.map(d => d.state))].map(state =>
    el('span', {}, signs[state], ' ', words(state)));
  return box('habit-track', bold(words('count', { n: trial.count })), el('ol', { class: 'habit-grid' }, ...days),
    el('small', { 'aria-hidden': 'true' }, ...legend));
}

// The contract gives both endpoints for the lead finding and a gain for each other one.
export function projection({ path, goal, findings }, finding) {
  if (!goal || !path || (!finding.path_gain && finding !== findings[0]) || !finding.saves) return null;
  const gain = finding === findings[0] ? path.gain : finding.path_gain;
  const [start, end] = path.now;
  const after = finding === findings[0] ? path.with[1] :
    Math.min(path.target, (Math.round(end * 100) + Math.round(gain * 100)) / 100);
  const plot = byId('habit-plot').content.firstElementChild.cloneNode(true);
  const y = n => 126 - 110 * n / path.target;
  for (const [key, from, to] of [['pace', start, end], ['less', path.with[0], after]]) {
    plot.querySelector('.' + key).setAttribute('d', 'M10 ' + y(from) + ' L300 ' + y(to));
    plot.querySelector('.' + key + '-end').setAttribute('cy', y(to));
  }
  return box('habit-card habit-path',
    el('h3', {}, words('gain', { name: goal.name, amount: rupees(gain), date: dateName(path.to) })),
    pair(goal.name, path.target), plot, pair(dateName(path.from), start),
    box('habit-pace', pair(words('pace'), end)), box('habit-less', pair(words('less'), after)));
}
