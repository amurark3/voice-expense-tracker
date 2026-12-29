// The yellow card of the goal that the savings go to first.
import { el } from './dom.js';
import { action, line, pot } from './goalpage.js';
import { sooner } from './goalway.js';
import { box, dateName, digits, rupees, words } from './habit_charts.js';
import { fill, t } from './i18n.js';

/** goal: { saved, target, by, left, rate_day }. The words below it follow the changes that are picked. */
export function goalCard(data, goal, jobs) {
  const { name } = data.goal;
  if (!goal) return action('habit-goal', 'pot-row', jobs.goal, el('bdi', {}, name), ' ›');
  const bar = line('goal-bar', el('i', { 'aria-hidden': 'true' }));
  bar.style.setProperty('--part', Math.min(100, 100 * goal.saved / goal.target) + '%');
  const note = el('p', { class: 'habit-sooner' });
  const title = el('bdi', {}, name);
  const about = [fill('goals_of', { amount: rupees(goal.target) }), goal.by && fill('goals_by', { date: dateName(goal.by) })];
  const put = data.example ? jobs.demo : () => jobs.putIn(goal);
  const node = box('habit-card sun habit-goal', box('habit-goal-top', pot(goal), el('div', {},
    el('h3', {}, data.example ? title : action('habit-goal', 'pot-link', jobs.goal, title, '\u00a0›')),
    el('strong', { class: 'big' }, rupees(goal.saved)), ' ', el('small', {}, about.filter(Boolean).join(' · ')))),
  bar, note, goal.left > 0 ? action('habit-put-in', 'button dark', put, t('goals_put')) : null);
  return { node, picked(saves) {
    const days = sooner(goal, saves);
    note.replaceChildren(days > 0 ? words('picked') + ': ' +
      fill(days === 1 ? 'goals_one_sooner' : 'goals_sooner', { count: digits(days) }) : '');
  } };
}

/** While a week is being tried: what keeping to it could bring. Worked out from what one of them usually costs. */
export function promise(data, trial, goal) {
  const found = data.findings.find(f => f.id === trial.finding && f.kind === 'often' && f.count > 0);
  const amount = found ? Math.round(found.total / found.count * (trial.usual - trial.limit) / 10) * 10 : 0;
  const text = amount > 0 ? words('promise', { amount: rupees(amount), name: data.goal.name }) : data.goal.name;
  return box('habit-card sun habit-goal', box('habit-goal-top', goal ? pot(goal) : null,
    el('div', {}, el('h3', {}, text), el('p', {}, words('one_tap')))));
}
