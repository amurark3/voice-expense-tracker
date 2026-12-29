// The first page of the goals: what is saved in all, and a card of the same kind for each goal. The first one is yellow.
import { el } from './dom.js';
import { dateName, rupees } from './format.js';
import { action, days, line, pot, tools } from './goalpage.js';
import { sooner } from './goalway.js';
import { digits } from './habit_charts.js';
import { fill, t } from './i18n.js';

const MOST = 12; // the server takes no more
const LONGEST = 60; // months. What takes longer than that is no way there
const MONTH = 30;
const sum = (goals, key) => goals.reduce((all, goal) => all + Math.round(goal[key] * 100), 0) / 100;

function add(id, goals, jobs) {
  return goals.length < MOST ? action(id, 'button primary goal-add', () => jobs.edit({}), '+ ', t('goals_new')) : null;
}

function cover(goals, jobs) {
  const head = !goals.length ? [el('h2', {}, t('goals_question'))] : [
    el('p', { class: 'over' }, t('goals_yours')),
    el('h2', { class: 'goal-sum' }, fill('goals_sum', { amount: rupees(sum(goals, 'saved')) })),
    el('p', {}, goals.length === 1 ? fill('goals_of', { amount: rupees(goals[0].target) }) :
      fill('goals_for', { count: digits(goals.length), amount: rupees(sum(goals, 'target')) }))];
  return el('header', { class: 'cover with-side' }, line('cover-words', ...head), add('goals-new', goals, jobs));
}

/** The date and the days to it, in a few words. */
export function when(goal, today) {
  if (goal.state === 'reached') return t('goals_reached');
  if (!goal.by) return t('goals_undated');
  const left = days(today, goal.by);
  const by = fill('goals_by', { date: dateName(goal.by) });
  return left > 0 ? by + ' · ' + fill(left === 1 ? 'goals_one_left' : 'goals_days', { count: digits(left) }) : by;
}

export function bar(goal) {
  const node = line('goal-bar', el('i', { 'aria-hidden': 'true' }));
  node.style.setProperty('--part', (goal.state === 'reached' ? 100 : Math.min(99, 100 * goal.saved / goal.target)) + '%');
  return node;
}

const earlier = count => fill(count === 1 ? 'goals_one_sooner' : 'goals_sooner', { count: digits(count) });

/** One sentence below the bar: what the biggest habit saving would change, else when it is ready, else what is left. */
function outlook(goal, today, best, jobs) {
  if (goal.state === 'reached' || !(goal.left > 0)) return null;
  const count = best ? sooner(goal, best.saves) : 0;
  if (count) return action('goal-habit', 'goal-habit', jobs.habit, fill('goals_with', { name: best.name }) + ': ' + earlier(count), ' ›');
  const wait = goal.by || !goal.ready_on ? 0 : Math.ceil(days(today, goal.ready_on) / MONTH);
  const text = wait === 1 ? t('goals_month') : wait > 1 && wait <= LONGEST ? fill('goals_months', { count: digits(wait) }) :
    fill('goals_to_go', { amount: rupees(goal.left) });
  return el('p', { class: 'goal-need' }, text);
}

function card(goal, isFirst, { habits, today }, jobs) {
  const reached = goal.state === 'reached';
  // The savings go to the first goal, so only there a habit shortens the way.
  const best = habits?.goal?.id === goal.id ? habits.findings.find(finding => finding.saves > 0) : null;
  const node = el('section', { class: 'goal-card' + (isFirst ? ' sun' : '') + (reached ? ' reached' : '') },
    line('goal-top', action('pot-' + goal.id, 'goal-head', () => jobs.select(goal), pot(goal),
      el('span', {}, el('bdi', { class: 'pot-name' }, goal.name), el('span', { 'aria-hidden': 'true' }, '\u00a0›'), el('small', {}, when(goal, today)))),
    tools(goal, jobs, { ids: ['edit-' + goal.id, 'delete-' + goal.id], style: 'icon-button', bare: true })),
    bar(goal), line('goal-amounts', el('strong', {}, rupees(goal.saved)), el('span', {}, fill('goals_of', { amount: rupees(goal.target) }))),
    outlook(goal, today, best, jobs),
    reached ? null : line('pot-actions', action('put-' + goal.id, isFirst ? 'button on-sun' : 'button primary', () => jobs.move(goal, 'put'), t('goals_put'))));
  // The whole card opens it. Its buttons do their own work, and are what a keyboard or a screen reader finds.
  node.addEventListener('click', ({ target }) => { if (!target?.closest?.('button')) jobs.select(goal); });
  return node;
}

function starts(edit) {
  const examples = { trip: 'goals_trip', phone: 'goals_phone', festival: 'goals_festival', emergency: 'goals_emergency' };
  return line('pot-starts', ...Object.entries(examples).map(([key, word]) =>
    action('start-' + key, 'goal-card goal-start', () => edit({ name: t(word) }), pot({ target: 1, saved: 0 }), el('strong', {}, t(word)))));
}

const buying = jobs => line('card navy goal-buying', el('div', {}, el('h3', {}, t('goals_thinking')), el('p', {}, t('goals_thinking_text'))),
  action('goals-buy', 'button primary', jobs.buy, t('buy_open')));

export function overview(week, jobs) {
  const { goals, first, reached } = week.goals;
  const running = [...goals.filter(goal => goal.id === first), ...goals.filter(goal => goal.id !== first)];
  const all = [...running, ...reached];
  return [cover(all, jobs), line('pot-paper goal-paper',
    all.length ? line('goal-cards', ...all.map(goal => card(goal, goal.id === first, week, jobs))) : starts(jobs.edit), buying(jobs))];
}
