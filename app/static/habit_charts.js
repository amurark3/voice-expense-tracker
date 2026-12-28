// Keep all figures in normal text flow. Only the marks themselves are decorative.
import { byId, el } from './dom.js';
import { dateName as dateLabel, rupees as currency } from './format.js';
import { categoryNode } from './labels.js';
import { fill, language, t } from './i18n.js';
import { datesLang } from './languages.js';
import { shiftDay } from './sums.js';

export const digits = value => {
  const zero = t('habits_zero');
  if (zero.length !== 1 || zero === '0') return String(value);
  return String(value).replace(/\d/g, d => String.fromCharCode(zero.charCodeAt(0) + Number(d)));
};
export const dateName = date => digits(dateLabel(date));
export const rupees = n => digits(currency(n));
const estimate = n => rupees(Math.round(n / 10) * 10);
export const words = (key, values = {}) => fill('hpage_' + key, values);
export const box = (style, ...parts) => el('div', { class: style }, ...parts);
const bold = value => el('strong', {}, value);
const mark = (style, fraction) => {
  const node = el('i', { class: style, 'aria-hidden': 'true' });
  node.style.setProperty('--part', Math.min(1, Math.max(0, fraction || 0)));
  return node;
};
const pair = (label, amount) => box('habit-pair', el('span', {}, label), bold(rupees(amount)));
const weekday = (date, width = 'long') => new Intl.DateTimeFormat(datesLang(language()),
  { timeZone: 'UTC', weekday: width }).format(new Date(date));

function bars(values, labels) {
  const peak = Math.max(...values);
  const wide = values.some(n => rupees(n).length > 7) || labels;
  return el('ol', { class: 'habit-bars' + (wide ? ' across' : '') }, ...values.map((amount, i) =>
    el('li', {}, labels ? el('span', {}, labels[i]) : el('span', {},
      el('span', { class: 'unseen' }, words('week', { n: digits(i + 1) })),
      el('span', { 'aria-hidden': 'true' }, digits(i + 1))), mark('habit-bar', amount / peak),
      bold(rupees(amount)))));
}

export function habitChart(finding) {
  const { weeks, usual, weekday: day } = finding;
  if (weeks?.length) return bars(weeks);
  if (usual && day) return bars([usual.other, usual.day],
    [words('other'), weekday(shiftDay('2024-01-01', day - 1))]);
  if (finding.kind === 'well' && !finding.count) return null;
  return pair(finding.kind === 'small' || finding.count === 1 ? finding.name :
    fill('answer_count', { count: digits(finding.count) }), finding.total);
}

/** With something to keep, those come first and have the bars. What cannot be saved on, such as the rent, is only listed. */
export function categories(rows) {
  const free = rows.filter(row => row.keep >= 5);
  const drawn = free.length ? free : rows;
  const peak = Math.max(...drawn.map(row => row.amount));
  return el('ul', { class: 'habit-categories' }, ...drawn.map(({ category, amount, keep }) => {
    const whole = mark('habit-whole', amount / peak);
    whole.append(mark('habit-keep', keep / amount));
    return el('li', {}, pair(categoryNode('span', category), amount), whole,
      keep >= 5 ? el('small', {}, words('keep', { amount: estimate(keep) })) : null);
  }), ...rows.filter(row => !drawn.includes(row)).map(({ category, amount }) =>
    el('li', { class: 'habit-fixed' }, pair(categoryNode('span', category), amount))));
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
  return box('habit-track', trial.state !== 'running' || trial.finding.startsWith('day-') ? null : bold(words('count', { n: digits(trial.count) })), el('ol', { class: 'habit-grid' }, ...days),
    el('small', { 'aria-hidden': 'true' }, ...legend));
}

/** The way to the date: at this pace, and with the change. Each line is named below the picture, where no two names can meet. */
export function pathPlot(path, gain, after) {
  if (!(gain >= 5)) return null; // told in tens
  const [start, end] = path.now;
  const plot = byId('habit-plot').content.firstElementChild.cloneNode(true);
  const y = n => 126 - 110 * n / path.target;
  for (const [key, from, to] of [['pace', start, end], ['less', path.with[0], after]]) {
    plot.querySelector('.' + key).setAttribute('d', 'M10 ' + y(from) + ' L300 ' + y(to));
    plot.querySelector('.' + key + '-end').setAttribute('cy', y(to));
  }
  return [pair(t('chat_target'), path.target), plot,
    box('habit-pair habit-ends', el('span', {}, t('today')), el('span', {}, dateName(path.to))),
    box('habit-pace', pair(words('pace'), Math.floor(end / 10) * 10)), box('habit-less', pair(words('less'), Math.floor(after / 10) * 10))];
}

// The contract gives both endpoints for the lead finding and a gain for each other one.
export function projection({ path, goal, findings }, finding) {
  if (!goal || !path || (!finding.path_gain && finding !== findings[0]) || !finding.saves) return null;
  const gain = finding === findings[0] ? path.gain : finding.path_gain;
  const after = finding === findings[0] ? path.with[1] :
    Math.min(path.target, (Math.round(path.now[1] * 100) + Math.round(gain * 100)) / 100);
  const plot = pathPlot(path, gain, after);
  return plot && box('habit-card habit-path',
    el('h3', {}, words('gain', { name: goal.name, amount: estimate(gain), date: dateName(path.to) })), pair(goal.name, path.target), ...plot.slice(1));
}
