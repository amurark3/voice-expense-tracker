import { el } from './dom.js';
import { action, pot } from './goalpage.js';
import { dateName, digits, rupees, box, categories, habitChart, projection, tryChart, words } from './habit_charts.js';
import { goalCard, promise } from './habit_goal.js';
import { heatmap } from './habit_heat.js';
import { insightCard } from './habit_insights.js';
import { nudge, reminder } from './habit_nudge.js';
import { swapCard, swapsFrom } from './habit_swaps.js';
import { fill, t } from './i18n.js';
import { shiftDay } from './sums.js';

const heading = text => el('h3', {}, text);
const note = text => el('p', {}, text);
const tag = text => el('p', { class: 'tag' }, text);
const card = (...parts) => box('habit-card', ...parts);
const page = (...parts) => box('habit-paper', ...parts);
const board = (...parts) => box('habit-paper board', ...parts);
const stack = (...parts) => box('stack', ...parts);
/** above: what it is about, or the way back. side: the one thing to do from here. */
const cover = (title, detail, above, side) => el('header', { class: 'cover with-side' }, box('cover-words',
  above,
  el('h2', { tabindex: '-1', id: 'habit-heading' }, title), detail && note(detail)), side);
const over = text => el('p', { class: 'over' }, text);
const tap = (id, job, text, style = 'button primary wide') => action('habit-' + id, style, job, text);
const row = (id, job, ...parts) => action('habit-' + id, 'pot-row', job,
  ...parts.map(part => typeof part === 'string' ? el('span', {}, part) : part), ' ›');
const monthly = n => words('monthly', { amount: rupees(n) });
const period = data => words('period', { n: digits(data.expenses) });
export const allowed = (data, f) => ['often', 'small', 'day'].includes(f.kind) && data.try?.state !== 'running';

/** What a try still waits for: the week itself, an answer, or where the money goes. */
const waits = ({ goal, ask_goal: ask, try: trial }) => ['running', 'unsure'].includes(trial.state) ||
  (trial.state === 'kept' && trial.saved > 0 && !trial.put && Boolean(goal || ask));

/** It has the first page while it runs, the morning after, and for a week while it waits. Then the habits are back. */
function leads(data, jobs) {
  const { try: trial } = data;
  if (data.example || !trial || trial.state === 'stopped') return false;
  if (trial.state === 'running' || jobs.receipt?.id === trial.id) return true;
  return jobs.week.today <= shiftDay(trial.to, waits(data) ? 7 : 1);
}

function reason(goal) {
  if (!goal) return '';
  if (!goal.fixed && goal.sooner > 0) return goal.name + ' · ' +
    fill(goal.sooner === 1 ? 'goals_one_sooner' : 'goals_sooner', { count: digits(goal.sooner) });
  if (goal.beyond) {
    const { name, amount } = goal.beyond;
    return words('covers', goal) + (name ? ' · ' + words('spare', { name, amount: rupees(amount) }) : '');
  }
  return goal.percent != null ? words('percent', { ...goal, percent: digits(goal.percent) }) : fill('habits_goal_reason', { goal: goal.name });
}

/** The card of the goal, or the way to a first one. saves: what the picked changes bring, for the words in it. */
function goalPart(data, jobs) {
  if (!data.goal) return data.example || data.ask_goal != null ? null : card(row('goal', jobs.goal, t('goals_question')));
  return goalCard(data, jobs.balance(data), jobs);
}
const nodeOf = part => part?.picked ? part.node : part;

/** Before a habit can be found: their own money, and what they keep buying. */
function soFar(data, jobs) {
  return card(heading(t('by_category')), categories(data.where), data.so_far ? note(data.so_far) : null,
    row('week', jobs.spent, t('this_week')));
}

function record({ done, example }) {
  if (!done.ended || example) return null;
  return box('habit-card habit-record', box('pot-ledger', words('worked'), el('strong', {}, digits(done.kept + ' / ' + done.ended))),
    done.kept_amount ? box('pot-ledger', fill('habits_kept_sum', { amount: rupees(done.kept_amount) })) : null,
    box('pot-ledger', words('total'), el('strong', {}, rupees(done.put))));
}

const wave = () => el('span', { class: 'wave', 'aria-hidden': 'true' }, ...Array.from({ length: 7 }, () => el('i', {})));

function first(data, jobs) {
  const need = ['days','expenses'].filter(k => data.missing[k] > 0).map(k =>
    data.missing[k] === 1 ? t(k === 'days' ? 'habits_one_day' : 'habits_one_expense') :
      words(k, { n: digits(data.missing[k]) }));
  const goal = data.goal || !data.expenses ? nodeOf(goalPart(data, jobs)) : card(row('goal', jobs.goal, t('goals_question')));
  return [cover(words('intro'), data.expenses ? need.join(' ') : words('detail'), over(words('title'))), board(
    box('habit-card sun', tag(words('quick')), heading(words('statement')), note(t('habits_quick_reason')),
      tap('statement', jobs.statement, t('statement_open'), 'button dark')),
    box('habit-card navy habit-tell', heading(words('tell')),
      box('habit-say', wave(), el('strong', {}, '“' + t('first_example') + '”')), note(t('mic_ready')))),
  board(stack(data.where.length ? soFar(data, jobs) : jobs.week.last_expense ? card(row('last', () => jobs.month(jobs.week.last_expense),
      el('strong', {}, dateName(jobs.week.last_expense)), el('span', {}, t('see_that_month')))) : null,
    card(row('example', jobs.example, words('example')))),
    stack(choices(data, jobs) ?? goal, record(data)))];
}

function findingCard(data, f, i, jobs, main = false) {
  const lead = main && f.saves > 0;
  return box('habit-card' + (f.kind === 'well' ? ' habit-well' : ''),
    lead ? tag(words('biggest')) : f.rising ? tag(words('up')) : null,
    heading(tap('finding-' + i, () => jobs.open(i), f.title + '\u00a0›', 'pot-link')),
    habitChart(f), note(f.text),
    lead && allowed(data, f) ? tap('try', data.example ? jobs.demo : () => jobs.open(i), words('try')) : null);
}

function findings(data, jobs) {
  return [cover(words('title'), period(data), jobs.back()),
    page(box('habit-all', ...data.findings.map((f, i) => findingCard(data, f, i, jobs))))];
}

/** The habits below the biggest one, each a line that opens it. */
function rest(data, jobs) {
  const others = data.findings.slice(1);
  if (!others.length) return null;
  return card(...others.map((f, i) => row('finding-' + (i + 1), () => jobs.open(i + 1),
    el('span', {}, f.title, f.kind === 'well' ? ' · ' + f.text : null), f.saves ? el('strong', {}, rupees(f.saves)) : null)),
  others.length > 1 ? tap('all', jobs.all, fill('show_all', { count: digits(data.findings.length) }), 'pot-link') : null);
}

function overview(data, jobs) {
  const { found } = jobs.insights;
  const goal = goalPart(data, jobs);
  const buy = data.example ? null : tap('buy', jobs.buy, t('buy_open'), 'button');
  const summary = data.could_free ? cover(monthly(data.could_free), reason(data.goal), over(words('free')), buy) :
    cover(words('title'), period(data), null, buy);
  return [summary, el('div', { id: 'habit-overview', class: 'habit-paper board' },
    stack(data.findings.length ? findingCard(data, data.findings[0], 0, jobs, true) : card(note(words('none'))),
      swapCard(jobs.picks.offer(found.swaps, swapsFrom(data)), jobs.picks, saves => goal?.picked?.(saves))),
    stack(insightCard(found, data, jobs),
      data.grid.length ? heatmap(data, jobs.day, { bought: jobs.bought, onChoose: date => { jobs.day = date; } }) : null)),
  board(stack(data.where.length ? card(heading(words('where')), categories(data.where)) : null),
    stack(nodeOf(goal), choices(data, jobs), rest(data, jobs), record(data)))];
}

function limit(usual, initial) {
  const input = el('input', { type: 'number', inputmode: 'numeric', id: 'habit-limit', min: 0, max: usual - 1, step: 1 });
  input.value = String(initial);
  return el('label', { class: 'habit-limit' }, words('limit'), input);
}

function plan(f, usual) {
  if (f.kind === 'often') return limit(usual, usual - 1);
  if (f.kind === 'day') return note(fill('habits_offer_day', { name: f.name, limit: rupees(f.usual.other).slice(1) }));
  return note(fill('habits_offer', { name: f.name, limit: digits(Math.floor(usual * 2 / 3)) }));
}

function detail(data, f, jobs) {
  const usual = Math.ceil(f.count / 4);
  return [cover(f.title, period(data), jobs.back()), board(
    stack(card(f.rising ? tag(words('up')) : null, habitChart(f), note(f.text)),
      allowed(data, f) ? box('habit-card habit-start', plan(f, usual),
        tap('start', data.example ? jobs.demo : b => jobs.start(b, f, usual), words('try'))) : null),
    stack(projection(data, f)))];
}

function choices(data, jobs, trial = null) {
  if (data.goal || !data.ask_goal || data.example || trial?.put) return null;
  const reached = jobs.week.goals?.reached?.length;
  const question = reached ? t('habits_next') : trial ? trial.text : t('habits_question');
  return box('habit-card sun habit-choices', heading(question),
    box('habit-options', ...['trip', 'phone', 'emergency', 'other'].map(icon =>
      tap(icon, () => jobs.choose(icon, trial), t(icon === 'other' ? 'habits_else' : 'goals_' + icon), 'button'))),
    tap('dismiss', jobs.dismiss, t('habits_keep_now'), 'pot-link'));
}

function running(data, trial, jobs) {
  const often = trial.finding.startsWith('often-') || data.findings.find(f => f.id === trial.finding)?.kind === 'often';
  return board(stack(card(tryChart(trial)),
    often ? card(limit(trial.usual, trial.limit), tap('change', jobs.change, t('save'), 'button wide')) : null),
  stack(data.goal ? promise(data, trial, jobs.balance(data)) : null,
    card(row('overview', jobs.overview, words('title')), data.goal ? row('goal', jobs.goal, el('bdi', {}, data.goal.name)) : null)));
}

/** A week that worked fills the page in yellow. Any other ends in what can be done next. */
function result(data, trial, jobs) {
  const { goal } = data;
  const kept = trial.state === 'kept' && trial.saved > 0;
  const previous = jobs.receipt?.id === trial.id ? jobs.receipt : null;
  const offer = kept && !trial.put && !previous;
  const same = trial.state === 'missed' ? data.findings.findIndex(f => f.id === trial.finding && allowed(data, f)) : -1;
  const jar = !previous || previous.goal === goal?.id ? jobs.balance(data) : null;
  const later = tap('later', jobs.overview, offer && goal ? t('buy_later') : words('title'), 'button');
  const dates = dateName(trial.from) + ' – ' + dateName(trial.to);
  if (!kept) return [cover(trial.title, trial.text, over(dates)), page(box('habit-narrow', card(tryChart(trial)),
    box('pot-actions', same < 0 ? null : tap('again', () => jobs.open(same), words('try'), 'button primary'), later), record(data)))];
  return [page(box('habit-card sun habit-reward', jar ? pot(jar, previous?.before) : null, el('small', {}, dates),
    el('h2', { tabindex: '-1', id: 'habit-heading' }, t('habits_kept')),
    note(trial.title + '. ' + words('saved', { amount: rupees(trial.saved) })),
    box('pot-actions', offer && goal ? tap('put', jobs.put, words('put', { amount: rupees(trial.saved), name: goal.name }), 'button dark') : null, later)),
  box('habit-narrow', offer && !goal ? choices(data, jobs, trial) ?? nodeOf(goalPart(data, jobs)) : null,
    goal && !offer ? nodeOf(goalPart(data, jobs)) : null, record(data)))];
}

function trialScreen(data, jobs) {
  const trial = data.try;
  const caption = words('running') + ' · ' + dateName(trial.from) + ' – ' + dateName(trial.to);
  if (trial.state === 'unsure') return [cover(trial.title, '', over(caption)), page(box('habit-narrow', card(tryChart(trial)),
    box('habit-card sun', heading(words('ask')), box('pot-actions', tap('kept', jobs.kept, words('yes'), 'button dark'),
      tap('missed', jobs.missed, words('no'), 'button')))))];
  if (trial.state !== 'running') return result(data, trial, jobs);
  const left = trial.days.filter(d => d.state === 'ahead').length;
  const days = left ? fill(left === 1 ? 'goals_one_left' : 'goals_days', { count: digits(left) }) + '. ' : '';
  return [cover(trial.title, days + words('track'), over(caption), tap('stop', jobs.stop, words('stop'), 'button')), running(data, trial, jobs)];
}

export function habitPage(data, screen, jobs) {
  const trial = !data.example && data.try && data.try.state !== 'stopped';
  if (screen === 'all') return findings(data, jobs);
  if (data.findings[screen]) return detail(data, data.findings[screen], jobs);
  const shown = trial && (screen === 'try' || (screen !== 'overview' && leads(data, jobs)));
  const main = shown ? trialScreen(data, jobs) :
    data.ready ? overview(data, jobs) : first(data, jobs);
  if (!data.example) {
    const alert = data.nudges && data.nudge && !(shown && data.nudge.kind === 'end') ? nudge(data.nudge, 'habit-mute') : null;
    const at = Math.min(1, main.length - 1);
    if (alert) main.splice(at, 0, alert);
    if (trial && !shown && waits(data)) main.splice(at, 0, tap('back', leads(data, jobs) ? jobs.home : jobs.result, data.try.title + ' ›', 'button habit-return'));
    if (data.try?.state === 'stopped' && jobs.stopping === data.try.id) main.splice(at, 0, box('habit-return', data.try.text || data.try.title));
    if (!alert && (data.ready || trial || !data.nudges)) {
      main.push(box('habit-paper habit-remind', reminder(data.nudges, data.nudges ? 'habit-mute' : 'habit-remind')));
    }
  }
  return main;
}
