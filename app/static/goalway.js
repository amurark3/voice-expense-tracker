// The way from today to the whole of a goal, only from figures that are known: what it takes, the pace so far, and what
// the biggest habit saving would bring. Each line is named below the picture, where no two names can meet.
import { byId, el } from './dom.js';
import { dateName, rupees } from './format.js';
import { days, line, monthly } from './goalpage.js';
import { digits } from './habit_charts.js';
import { fill, t } from './i18n.js';

const LONGEST = 60; // months. A saving that takes longer than that is no way there
const MONTH = 30;
const tens = amount => Math.floor(amount / 10) * 10;
const legend = (kind, label, amount) => line('habit-pair habit-' + kind, el('span', {}, label), amount == null ? null : el('strong', {}, rupees(amount)));

function plot(goal, ends) {
  const svg = byId('goal-plot').content.firstElementChild.cloneNode(true);
  const y = amount => 98 - 86 * Math.min(1, amount / goal.target);
  for (const [kind, amount] of Object.entries(ends)) {
    const drawn = amount != null;
    if (drawn) svg.querySelector('.' + kind).setAttribute('d', 'M10 ' + y(goal.saved) + ' L300 ' + y(amount));
    if (kind === 'now') continue;
    if (drawn) svg.querySelector('.' + kind + '-end').setAttribute('cy', y(amount));
    else svg.querySelector('.' + kind + '-end').remove();
  }
  return svg;
}

/** How many days earlier the money is there with so much more a month. More than a year of that is a guess, and not told. */
export function sooner(goal, saves) {
  const rate = goal.rate_day;
  if (!(rate > 0) || !(goal.left > 0) || !(saves > 0)) return 0;
  const days = Math.ceil(goal.left / rate) - Math.ceil(goal.left / (rate + saves / MONTH));
  return days <= 365 ? days : 0;
}

const picture = (goal, ends, last, ...names) => line('goal-path habit-path', plot(goal, ends),
  line('habit-pair habit-ends', el('span', {}, t('today')), el('span', {}, last)), ...names);

/** path: the pace so far, which the server knows only for the goal that comes first. */
function toDate(goal, left, best, path) {
  const known = path?.gain >= 5 ? path : null;
  const alone = best && Math.min(goal.target, goal.saved + best.saves * left / MONTH);
  const less = known ? known.with[1] : alone;
  return picture(goal, { pace: goal.target, now: known && known.now[1], less }, dateName(goal.by),
    legend('pace', fill('goals_needs', { amount: rupees(monthly(goal)) })),
    known && legend('now', t('hpage_pace'), tens(known.now[1])),
    less && legend('less', known ? t('hpage_less') : fill('goals_with', { name: best.name }), tens(less)));
}

function undated(goal, best, today) {
  const months = best && Math.ceil(goal.left / best.saves);
  if (months && months <= LONGEST) {
    const when = months === 1 ? t('goals_month') : fill('goals_months', { count: digits(months) });
    return picture(goal, { pace: null, now: null, less: goal.target }, rupees(goal.target),
      legend('less', fill('goals_with', { name: best.name })), el('p', { class: 'goal-need' }, when));
  }
  if (!goal.ready_on || days(today, goal.ready_on) <= 0) return null;
  return picture(goal, { pace: goal.target, now: null, less: null }, dateName(goal.ready_on),
    legend('pace', fill('goals_ready', { date: dateName(goal.ready_on) })));
}

/** best: the habit with the biggest saving, or nothing. Null when nothing is known, or nothing is left to do. */
export function way(goal, today, best, path) {
  if (goal.state === 'reached' || !(goal.left > 0)) return null;
  if (!goal.by) return undated(goal, best, today);
  const left = days(today, goal.by);
  return left > 0 ? toDate(goal, left, best, path) : null;
}
