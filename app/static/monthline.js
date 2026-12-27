// How the month adds up day by day, against the month before. Shapes are drawn in a box of 100 by 100, words are laid over it.
import { byId, el } from './dom.js';
import { dateName, dayNumber, monthWord, paiseAmount } from './format.js';
import { fill, t } from './i18n.js';
import { gridLines, marks } from './sums.js';

const FEWEST = 3; // days, before there is a line to see
const NAME = 0.17; // the height of a name as a part of the chart
const LABEL = 28; // the width of an amount, out of 100
const FAR_LEFT = 70; // where a name still has room to the right of its line's end
const STEPS = { ArrowLeft: -1, ArrowDown: -1, ArrowRight: 1, ArrowUp: 1, PageDown: -7, PageUp: 7, Home: -Infinity, End: Infinity };

function title({ month, until, change, since }) {
  const name = { month: monthWord(month) };
  if (change === 0) return fill('mpage_level', name);
  if (change < 0) return fill(until ? 'mpage_below' : 'mpage_below_end', name);
  return since === 1 ? fill('mpage_ahead', name) : fill('mpage_ahead_since', { ...name, day: dayNumber(since) });
}

/** Whether a line runs through the place of an amount: over the first days of the chart, right above a height. */
function isCrossed(sums, height, days) {
  return sums.slice(1, days).some((paise, index) => paise >= height.from && sums[index] <= height.to);
}

/** The amount stands at the left, unless a line runs through it there. */
function gridLine(paise, sums, highest, at) {
  const height = { from: paise, to: paise + NAME * highest };
  const isTaken = sums.some((one) => isCrossed(one, height, at.day(LABEL)));
  return place(el('span', { class: isTaken ? 'grid-line right' : 'grid-line' }, paise ? el('span', {}, paiseAmount(paise)) : null), null, at.y(paise));
}

const inside = (y) => Math.min(1 - NAME / 2, Math.max(NAME / 2, y));

/** Keeps two names apart, and both inside. Heights are parts of the chart from the top. */
function apart(one, other) {
  const [upper, lower] = one <= other ? [one, other] : [other, one];
  const push = Math.max(0, NAME - (lower - upper)) / 2;
  let high = inside(upper - push);
  const low = inside(Math.max(lower + push, high + NAME));
  high = Math.min(high, low - NAME);
  return one <= other ? [high, low] : [low, high];
}

const down = (part) => `calc(var(--tall) * ${part.toFixed(4)})`;

function place(node, x, y) {
  if (x !== null) node.style.left = `${x}%`;
  if (y !== null) node.style.top = down(y);
  return node;
}

function drawing(now, then, at, isFilled) {
  const plot = byId('month-line').content.firstElementChild.cloneNode(true);
  const path = (sums) => sums.map((paise, index) => `${index ? 'L' : 'M'}${at.x(index + 1).toFixed(2)} ${(at.y(paise) * 100).toFixed(2)}`).join('');
  plot.querySelector('.then-line').setAttribute('d', path(then));
  plot.querySelector('.now-line').setAttribute('d', path(now));
  if (isFilled) plot.querySelector('.now-area').setAttribute('d', `${path(now)}L${at.x(now.length)} 100L${at.x(1)} 100Z`);
  return plot;
}

/** Slides along the days with a finger, a mouse or the arrow keys, and says both amounts. */
function makeReadable(chart, { now, then, month, against }, at, tips) {
  const length = Math.max(now.length, then.length);
  const line = chart.appendChild(el('span', { class: 'day-line', hidden: true }));
  let day = now.length;

  function lines() {
    const sums = [[now[day - 1], monthWord(month)], [then[Math.min(day, then.length) - 1], monthWord(against.month)]];
    return sums.filter(([paise]) => paise !== undefined).map(([paise, name]) => [paiseAmount(paise), name]);
  }
  const nameOf = () => dateName(`${day <= now.length ? month : against.month}-${String(day).padStart(2, '0')}`);

  function say() {
    chart.setAttribute('aria-valuenow', day);
    chart.setAttribute('aria-valuetext', [nameOf(), ...lines().map(([amount, name]) => `${name} ${amount}`)].join(', '));
  }

  function show() {
    say();
    line.hidden = false;
    place(line, at.x(day), null);
    tips.show([[nameOf()], ...lines()], line.getBoundingClientRect());
  }

  function hide() {
    line.hidden = true;
    tips.hide();
  }

  function follow({ clientX }) {
    const box = chart.getBoundingClientRect();
    day = Math.min(length, Math.max(1, at.day(((clientX - box.left) / box.width) * 100)));
    show();
  }

  for (const [name, value] of Object.entries({ role: 'slider', tabindex: 0, 'aria-valuemin': 1, 'aria-valuemax': length })) chart.setAttribute(name, value);
  say();
  for (const name of ['pointermove', 'pointerdown']) chart.addEventListener(name, follow);
  for (const name of ['pointerleave', 'pointercancel', 'blur']) chart.addEventListener(name, hide);
  chart.addEventListener('focus', () => { if (chart.matches(':focus-visible')) show(); });
  chart.addEventListener('keydown', (event) => {
    if (event.key === 'Escape') hide();
    if (!(event.key in STEPS)) return;
    event.preventDefault();
    day = Math.min(length, Math.max(1, day + STEPS[event.key]));
    show();
  });
}

/** The name of each line at its end: beside the chart, or right at the end while the month is young. */
function names({ now, then, month, against }, at) {
  const [end, last] = [at.y(now.at(-1)), at.y(then.at(-1))];
  const isYoung = at.x(now.length) < FAR_LEFT;
  const [nowAt, thenAt] = isYoung ? [inside(end + (against.change > 0 ? -1.5 : 1.2) * NAME), inside(last)] : apart(end, last);
  const own = place(el('span', { class: 'now-name' }, monthWord(month)), isYoung ? at.x(now.length) : null, nowAt);
  const other = place(el('span', {}, monthWord(against.month)), null, thenAt);
  return { inside: isYoung ? own : null, beside: el('div', { class: 'line-names', 'aria-hidden': 'true' }, isYoung ? null : own, other) };
}

export function monthLine({ month, total, compare: against }, tips) {
  if (!against || !total || against.now_days.length < FEWEST) return [];
  const { now_days: now, then_days: then } = against;
  const length = Math.max(now.length, then.length);
  const grid = gridLines(Math.min(now[0], then[0]), Math.max(now.at(-1), then.at(-1)));
  const at = {
    x: (day) => ((day - 0.5) / length) * 100,
    day: (x) => Math.ceil((x / 100) * length),
    y: (paise) => 1 - (paise - grid[0]) / (grid.at(-1) - grid[0]),
  };
  const heading = title(against);
  const about = { now, then, month, against };
  const named = names(about, at);
  const chart = el('div', { class: 'line-plot', 'data-key': 'adding', 'aria-label': `${heading}. ${t('mpage_adding')}` },
    ...grid.map((paise) => gridLine(paise, [now, then], grid.at(-1) - grid[0], at)),
    drawing(now, then, at, grid[0] === 0),
    place(el('span', { class: 'line-dot' }), at.x(now.length), at.y(now.at(-1))), named.inside);
  makeReadable(chart, about, at, tips);
  const days = marks(length, [now.length]).map((day) =>
    place(el('span', { class: day === now.length ? 'last-day' : null }, String(day)), at.x(day), null));
  return [el('h3', {}, heading), el('p', { class: 'chart-note' }, t('mpage_adding')),
    el('div', { class: 'line-chart' }, chart, named.beside, el('div', { class: 'line-days', 'aria-hidden': 'true' }, ...days))];
}
