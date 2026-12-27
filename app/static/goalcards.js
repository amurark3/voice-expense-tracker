// The first page of the goals: what is saved in all, and a card of the same kind for each goal.
import { el } from './dom.js';
import { dateName, rupees } from './format.js';
import { action, days, line, pot, tools } from './goalpage.js';
import { way } from './goalway.js';
import { digits } from './habit_charts.js';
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

/** For the goal that the savings go to first: the habit that would shorten the way. */
function habitTip(goal, habits, best, jobs) {
  return best && habits.goal?.id === goal.id ? action('goal-habit', 'pot-tip goal-habit', jobs.habit,
    el('strong', {}, best.title), best.text, ' ›') : null;
}

function card(goal, habits, today, jobs) {
  const left = goal.by ? days(today, goal.by) : 0;
  const part = percent(goal);
  const bar = line('goal-bar', el('i', { 'aria-hidden': 'true' }));
  bar.style.setProperty('--part', part + '%');
  const reached = goal.state === 'reached';
  const best = habits?.findings.find(finding => finding.saves > 0);
  const path = habits?.goal?.id === goal.id ? habits.path : null;
  const more = reached ? [] : [way(goal, today, best, path), habitTip(goal, habits, best, jobs)].filter(Boolean);
  const node = el('section', { class: 'goal-card' + (reached ? ' reached' : '') + (more.length ? ' with-path' : '') },
    line('goal-about',
      line('goal-top', action('pot-' + goal.id, 'goal-head', () => jobs.select(goal), pot(goal),
        el('span', {}, el('bdi', { class: 'pot-name' }, goal.name), el('span', { 'aria-hidden': 'true' }, '\u00a0›'), el('small', {}, when(goal, left)))),
      tools(goal, jobs, { ids: ['edit-' + goal.id, 'delete-' + goal.id], style: 'icon-button', bare: true })),
      line('goal-measure', bar, el('strong', { class: 'goal-percent' }, digits(part) + '%')), line('goal-amounts', el('strong', {}, rupees(goal.saved)), el('span', {}, fill('goals_of', { amount: rupees(goal.target) }))),
      !more.length && goal.left > 0 ? el('p', { class: 'goal-need' }, fill('goals_to_go', { amount: rupees(goal.left) })) : null),
    more.length ? line('goal-help', ...more) : null,
    reached ? null : line('pot-actions', action('put-' + goal.id, 'button primary', () => jobs.move(goal, 'put'), t('goals_put'))));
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
