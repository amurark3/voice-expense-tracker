import { el } from './dom.js';
import { action, pot } from './goalpage.js';
import { dateName, digits, rupees, box, calendar, categories, habitChart, projection, tryChart, words } from './habit_charts.js';
import { nudge, reminder } from './habit_nudge.js';
import { fill, t } from './i18n.js';
import { shiftDay } from './sums.js';

const heading = text => el('h3', {}, text);
const note = text => el('p', {}, text);
const tag = text => el('strong', { class: 'habit-tag' }, text);
const card = (...parts) => box('habit-card', ...parts);
const page = (...parts) => box('habit-paper', ...parts);
const cover = (title, detail, above) => el('header', { class: 'cover' }, above,
  el('h2', { tabindex: '-1', id: 'habit-heading' }, title), detail && note(detail));
const tap = (id, job, text, style = 'button primary wide') => action('habit-' + id, style, job, text);
const row = (id, job, ...parts) => action('habit-' + id, 'pot-row', job, ...parts, ' ›');
const monthly = n => words('monthly', { amount: rupees(n) });
const period = data => words('period', { n: digits(data.expenses) });
const allowed = (data, f) => ['often', 'small', 'day'].includes(f.kind) && data.try?.state !== 'running';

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

function goalRow(data, jobs) {
  if (!data.goal) return data.example || data.ask_goal != null ? null : row('goal', jobs.goal, t('goals_question'));
  const balance = jobs.balance(data);
  const parts = [balance ? pot(balance) : null, el('bdi', {}, data.goal.name),
    balance ? el('strong', {}, rupees(balance.saved), ' ', fill('goals_of', { amount: rupees(balance.target) })) : null];
  return data.example ? box('pot-row', ...parts) : row('goal', jobs.goal, ...parts);
}

/** Before a habit can be found: their own money, and what they keep buying. */
function soFar(data, jobs) {
  return card(heading(t('by_category')), categories(data.where), data.so_far ? note(data.so_far) : null,
    row('week', jobs.spent, t('this_week')));
}

function record({ done, example }) {
  if (!done.ended || example) return null;
  return box('habit-record', box('pot-ledger', words('worked'), el('strong', {}, digits(done.kept + ' / ' + done.ended))),
    done.kept_amount ? box('pot-ledger', fill('habits_kept_sum', { amount: rupees(done.kept_amount) })) : null,
    box('pot-ledger', words('total'), el('strong', {}, rupees(done.put))));
}

function first(data, jobs) {
  const need = ['days','expenses'].filter(k => data.missing[k] > 0).map(k =>
    data.missing[k] === 1 ? t(k === 'days' ? 'habits_one_day' : 'habits_one_expense') :
      words(k, { n: digits(data.missing[k]) }));
  return [cover(words('intro'), data.expenses ? need.join(' ') : words('detail')), page(
    data.where.length ? soFar(data, jobs) : jobs.week.last_expense ? row('last', () => jobs.month(jobs.week.last_expense),
      el('strong', {}, dateName(jobs.week.last_expense)), el('span', {}, t('see_that_month'))) : null,
    card(tag(words('quick')), heading(words('statement')), note(t('habits_quick_reason')),
      tap('statement', jobs.statement, t('statement_open'))),
    data.expenses ? null : box('habit-card habit-tell', heading(words('tell')), note('“' + t('first_example') + '”')),
    row('example', jobs.example, words('example')),
    choices(data, jobs) ?? (data.goal || !data.expenses ? goalRow(data, jobs) : row('goal', jobs.goal, t('goals_question'))), record(data))];
}

function findingCard(data, f, i, jobs, main = false) {
  const lead = main && f.saves > 0;
  return box('habit-card' + (f.kind === 'well' ? ' habit-well' : ''),
    lead ? tag(words('biggest')) : f.rising ? tag(words('up')) : null,
    heading(tap('finding-' + i, () => jobs.open(i), f.title + ' ›', 'pot-link')),
    habitChart(f), note(f.text),
    lead && allowed(data, f) ? tap('try', data.example ? jobs.demo : () => jobs.open(i), words('try')) : null);
}

function findings(data, jobs) {
  return [cover(words('title'), period(data), jobs.back()),
    page(...data.findings.map((f, i) => findingCard(data, f, i, jobs)))];
}

function overview(data, jobs) {
  const [lead, ...others] = data.findings;
  const summary = data.could_free ? cover(monthly(data.could_free), reason(data.goal), note(words('free'))) :
    cover(words('title'), period(data));
  const rows = others.map((f, i) => row('finding-' + (i + 1), () => jobs.open(i + 1),
    el('span', {}, f.title, f.kind === 'well' ? ' · ' + f.text : null), f.saves ? el('strong', {}, rupees(f.saves)) : null));
  if (data.could_free) summary.classList.toggle('habit-total', true);
  return [summary, page(
    lead ? findingCard(data, lead, 0, jobs, true) : note(words('none')),
    choices(data, jobs),
    ...rows, others.length > 1 ? tap('all', jobs.all, fill('show_all', { count: digits(data.findings.length) }), 'pot-link') : null,
    goalRow(data, jobs), data.goal && !data.example ? tap('buy', jobs.buy, t('buy_open'), 'pot-link') : null,
    record(data)),
    page(data.where.length ? card(heading(words('where')), categories(data.where)) : null,
      data.grid.length ? calendar(data) : null)];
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
  return [cover(f.title, period(data), jobs.back()), page(projection(data, f),
    card(f.rising ? tag(words('up')) : null, habitChart(f), note(f.text)),
    allowed(data, f) ? box('habit-start', plan(f, usual),
      tap('start', data.example ? jobs.demo : b => jobs.start(b, f, usual), words('try'))) : null)];
}

function running(data, trial, jobs) {
  const often = trial.finding.startsWith('often-') || data.findings.find(f => f.id === trial.finding)?.kind === 'often';
  const remaining = trial.days.filter(d => d.state === 'ahead').length;
  return page(tryChart(trial),
    often ? card(limit(trial.usual, trial.limit), tap('change', jobs.change, t('save'), 'button wide')) : null,
    remaining ? note(fill(remaining === 1 ? 'goals_one_left' : 'goals_days', { count: digits(remaining) })) : null,
    note(words('track')), data.goal ? goalRow(data, jobs) : null, tap('overview', jobs.overview, words('title'), 'pot-link'));
}

function choices(data, jobs, trial = null) {
  if (data.goal || !data.ask_goal || data.example || trial?.put) return null;
  const reached = jobs.week.goals?.reached?.length;
  const question = reached ? t('habits_next') : trial ? trial.text : t('habits_question');
  return box('habit-choices', heading(question),
    box('habit-options', ...['trip', 'phone', 'emergency', 'other'].map(icon =>
      tap(icon, () => jobs.choose(icon, trial), t(icon === 'other' ? 'habits_else' : 'goals_' + icon), 'button'))),
    tap('dismiss', jobs.dismiss, t('habits_keep_now'), 'pot-link'));
}

function result(data, trial, jobs) {
  const { goal } = data;
  const kept = trial.state === 'kept' && trial.saved > 0;
  const previous = jobs.receipt?.id === trial.id ? jobs.receipt : null;
  const offer = kept && !trial.put && !previous;
  const same = trial.state === 'missed' ? data.findings.findIndex(f => f.id === trial.finding && allowed(data, f)) : -1;
  const jar = !previous || previous.goal === goal?.id ? jobs.balance(data) : null;
  return page(kept ? box('habit-reward', jar ? pot(jar, previous?.before) : null,
    heading(t('habits_kept'))) : tryChart(trial),
    offer && goal ? tap('put', jobs.put, words('put', { amount: rupees(trial.saved), name: goal.name })) : null,
    offer && !goal ? choices(data, jobs, trial) ?? goalRow(data, jobs) : null,
    same < 0 ? null : tap('again', () => jobs.open(same), words('try')),
    tap('later', jobs.overview, offer && goal ? t('buy_later') : words('title'), 'button wide'),
    kept && goal && !offer ? goalRow(data, jobs) : null, record(data));
}

function trialScreen(data, jobs) {
  const trial = data.try;
  const dates = dateName(trial.from) + ' – ' + dateName(trial.to);
  const caption = trial.state === 'running' ? words('running') + ' · ' + dates : dates;
  const head = cover(trial.title, ['kept', 'unsure'].includes(trial.state) ? '' : trial.text, note(caption));
  if (trial.state === 'unsure') return [head, page(tryChart(trial), card(heading(words('ask')),
    tap('kept', jobs.kept, words('yes')), tap('missed', jobs.missed, words('no'), 'button wide')))];
  if (trial.state === 'running') head.append(tap('stop', jobs.stop, words('stop'), 'button on-cover'));
  if (trial.state === 'running') return [head, running(data, trial, jobs)];
  return [head, result(data, trial, jobs)];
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
    if (alert) main.splice(1, 0, alert);
    if (trial && !shown && waits(data)) main.splice(1, 0, tap('back', leads(data, jobs) ? jobs.home : jobs.result, data.try.title, 'pot-link habit-return'));
    if (data.try?.state === 'stopped' && jobs.stopping === data.try.id) main.splice(1, 0, box('habit-return', data.try.text || data.try.title));
    if (!alert && (data.ready || trial || !data.nudges)) {
      main.at(-1).append(reminder(data.nudges, data.nudges ? 'habit-mute' : 'habit-remind'));
    }
  }
  return main;
}
