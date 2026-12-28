// One goal: what is in it, what went in and out, whether it will be ready in time and what would help.
import { el } from './dom.js';
import { dayName, rupees } from './format.js';
import { bar, when } from './goalcards.js';
import { action, line, pot, tools } from './goalpage.js';
import { sooner, way } from './goalway.js';
import { digits } from './habit_charts.js';
import { fill, t } from './i18n.js';

const MOST = 4; // of the habits that would help
const row = (title, about, amount, ...more) => el('li', { class: 'goal-row' }, el('span', {}, el('strong', {}, title), el('small', {}, about)),
  el('strong', { class: 'amount' }, amount), ...more);

function history(moves, today, undo) {
  const rows = [...moves].sort((a, b) => b.day.localeCompare(a.day)).map(move => {
    const amount = (move.amount < 0 ? '−\u00a0' : '+\u00a0') + rupees(Math.abs(move.amount));
    const date = dayName(move.day, today);
    const back = move.batch_id == null ? null : action('undo-' + move.id, 'pot-link', button => undo(move.batch_id, button), t('undo'));
    back?.setAttribute('aria-label', [t('undo'), amount, date].join(' '));
    return row(t(move.amount < 0 ? 'goals_came_out' : 'goals_went_in'), date, amount, back);
  });
  return el('section', { class: 'card' }, el('h3', {}, t('goals_moves')), rows.length ? el('ul', { class: 'pot-moves' }, ...rows) : null,
    el('p', { class: 'pot-note' }, t('goals_note')));
}

/** The habits that cost the most, and what each would do for this goal. Only the first goal gets their savings. */
function helps(goal, habits, jobs) {
  if (habits?.goal?.id !== goal.id || !(goal.left > 0)) return null;
  const found = habits.findings.map((finding, at) => ({ ...finding, at })).filter(({ saves }) => saves > 0).slice(0, MOST);
  if (!found.length) return null;
  return el('section', { class: 'card' }, el('h3', {}, t('goals_helps')), ...found.map(({ at, name, saves }) => {
    const count = sooner(goal, saves);
    return action('goal-help-' + at, 'goal-row', () => jobs.habit(at), el('span', {}, el('strong', {}, name),
      count ? el('small', {}, fill(count === 1 ? 'goals_one_sooner' : 'goals_sooner', { count: digits(count) })) : null),
    el('strong', { class: 'amount' }, fill('hpage_monthly', { amount: rupees(saves) })), ' ›');
  }));
}

function inIt(goal, isFirst, jobs) {
  const reached = goal.state === 'reached';
  const put = reached ? action('goals-new', 'button dark', () => jobs.edit({}), t('goals_new')) :
    action('goals-put', 'button dark', () => jobs.move(goal, 'put'), t('goals_put'));
  const take = action('goals-take', 'button', () => jobs.move(goal, 'take'), t('goals_take'));
  take.disabled = !goal.saved;
  const left = goal.left > 0 ? ' · ' + fill('goals_to_go', { amount: rupees(goal.left) }) : '';
  return el('section', { class: 'card sun goal-inside' }, line('goal-inside-top', pot(goal), line('', el('strong', { class: 'pot-sum' }, rupees(goal.saved)),
    el('p', {}, fill('goals_of', { amount: rupees(goal.target) }) + left))), bar(goal),
  goal.state === 'late' && goal.text ? el('p', { class: 'goal-text' }, goal.text) : null, line('pot-actions', put, take),
  isFirst || reached ? null : action('goals-first', 'pot-link', b => jobs.first(goal, b), t('goals_first')));
}

function inTime(goal, today, habits) {
  const isFirst = habits?.goal?.id === goal.id;
  const picture = way(goal, today, isFirst ? habits.findings.find(finding => finding.saves > 0) : null, isFirst ? habits.path : null);
  return picture && el('section', { class: 'card navy' }, el('h3', {}, t('goals_in_time')), picture);
}

export function detail(goal, week, jobs) {
  const { today, habits, goals: { first } } = week;
  const head = el('header', { class: 'cover with-side' }, line('cover-words', action('goals-back', 'pot-link over', jobs.open, '‹ ', t('goals_all')),
    el('h2', {}, el('bdi', { class: 'pot-name' }, goal.name)), el('p', {}, when(goal, today))),
  tools(goal, jobs, { ids: ['goals-edit', 'goals-remove'], style: 'button' }));
  return line('pot-main', head, line('pot-paper board', line('stack', inIt(goal, goal.id === first, jobs), inTime(goal, today, habits)),
    line('stack', history(goal.moves, today, jobs.undo), helps(goal, habits, jobs))));
}
