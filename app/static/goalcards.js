// The first page of the goals: what is saved in all, and a card of the same kind for each goal.
import { el } from './dom.js';
import { dateName, rupees } from './format.js';
import { action, days, line, pot } from './goalpage.js';
import { digits, pathPlot } from './habit_charts.js';
import { fill, t } from './i18n.js';

const MOST = 12; // the server takes no more
const percent = goal => goal.state === 'reached' ? 100 : Math.min(99, Math.round(100 * goal.saved / goal.target));
const sum = (goals, key) => goals.reduce((all, goal) => all + Math.round(goal[key] * 100), 0) / 100;

function add(id, goals, jobs) {
  return goals.length < MOST ? action(id, 'button primary goal-add', () => jobs.edit({}), '+ ', t('goals_new')) : null;
}

function cover(goals, jobs) {
  const head = !goals.length ? [el('h2', {}, t('goals_question'))] : [
    el('p', { class: 'goal-yours' }, t('goals_yours')),
    el('h2', { class: 'goal-sum' }, fill('goals_sum', { amount: rupees(sum(goals, 'saved')) })),
    el('p', {}, goals.length === 1 ? fill('goals_of', { amount: rupees(goals[0].target) }) :
      fill('goals_for', { count: digits(goals.length), amount: rupees(sum(goals, 'target')) }))];
  return el('header', { class: 'cover goal-cover' }, line('', ...head), add('goals-new', goals, jobs));
}

/** The date and the days to it, in a few words. */
function when(goal, left) {
  if (goal.state === 'reached') return t('goals_reached');
  if (!goal.by) return t('goals_undated');
  const by = fill('goals_by', { date: dateName(goal.by) });
  return left > 0 ? by + ' · ' + fill(left === 1 ? 'goals_one_left' : 'goals_days', { count: digits(left) }) : by;
}

/** What it takes from here: so much a month to the date, or the day it will be ready. */
function needs(goal, left) {
  if (goal.state === 'reached') return null;
  if (goal.by && left > 0 && goal.rate_day) {
    // "About" is a round number: up to the next 50, so that it is never too little.
    const month = Math.min(goal.left, goal.rate_day * 30);
    return fill('goals_pace', { month: rupees(month < 1000 ? Math.ceil(month) : Math.ceil(month / 50) * 50),
      day: rupees(Math.ceil(goal.rate_day)) });
  }
  if (!goal.by && goal.ready_on) return fill('goals_ready', { date: dateName(goal.ready_on) });
  return goal.left > 0 ? fill('goals_to_go', { amount: rupees(goal.left) }) : null;
}

/** For the goal that the savings go to first: the way to its date, and the habit that would shorten it. */
function help(goal, habits, jobs) {
  if (!habits || habits.goal?.id !== goal.id) return [];
  const best = habits.findings.find(finding => finding.saves > 0);
  if (!best) return [];
  const path = habits.path && habits.findings[0] === best ? pathPlot(habits.path, habits.path.gain, habits.path.with[1]) : null;
  return [path && line('goal-path habit-path', ...path),
    action('goal-habit', 'pot-tip goal-habit', jobs.habit, el('strong', {}, best.title), best.text, ' ›')].filter(Boolean);
}

function card(goal, habits, today, jobs) {
  const left = goal.by ? days(today, goal.by) : 0;
  const part = percent(goal);
  const bar = line('goal-bar', el('i', { 'aria-hidden': 'true' }));
  bar.style.setProperty('--part', part + '%');
  const reached = goal.state === 'reached';
  const need = needs(goal, left);
  const more = help(goal, habits, jobs);
  const node = el('section', { class: 'goal-card' + (reached ? ' reached' : '') + (more.length > 1 ? ' with-path' : '') },
    line('goal-about',
      action('pot-' + goal.id, 'goal-head', () => jobs.select(goal), pot(goal),
        el('span', {}, el('bdi', { class: 'pot-name' }, goal.name), el('small', {}, when(goal, left))),
        el('strong', { class: 'goal-percent' }, digits(part) + '%')),
      bar, line('goal-amounts', el('strong', {}, rupees(goal.saved)), el('span', {}, fill('goals_of', { amount: rupees(goal.target) }))),
      need && el('p', { class: 'goal-need' }, need)),
    more.length ? line('goal-help', ...more) : null,
    line('pot-actions', reached ? null : action('put-' + goal.id, 'button primary', () => jobs.move(goal, 'put'), t('goals_put')),
      action('open-' + goal.id, 'button', () => jobs.select(goal), t('goals_open')),
      action('edit-' + goal.id, 'button', () => jobs.edit(goal), t('goals_edit'))));
  // The whole card opens it. Its buttons do their own work, and are what a keyboard or a screen reader finds.
  node.addEventListener('click', ({ target }) => { if (!target?.closest?.('button')) jobs.select(goal); });
  return node;
}

function starts(edit) {
  const examples = { trip: 'goals_trip', phone: 'goals_phone', festival: 'goals_festival', emergency: 'goals_emergency' };
  return line('pot-starts', ...Object.entries(examples).map(([key, word]) =>
    action('start-' + key, 'pot-row', () => edit({ name: t(word) }), pot({ target: 1, saved: 0 }), el('strong', {}, t(word)))));
}

export function overview(week, jobs) {
  const { goals, first, reached } = week.goals;
  const running = [...goals.filter(goal => goal.id === first), ...goals.filter(goal => goal.id !== first)];
  const all = [...running, ...reached];
  return [cover(all, jobs), line('pot-paper goal-paper',
    all.length ? line('goal-cards', ...all.map(goal => card(goal, week.habits, week.today, jobs))) : starts(jobs.edit),
    line('goal-more', all.length > 1 ? add('goals-more', all, jobs) : null,
      action('goals-buy', 'button', jobs.buy, t('buy_open'))))];
}
