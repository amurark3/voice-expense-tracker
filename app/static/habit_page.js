import { el } from './dom.js';
import { dateName, rupees } from './format.js';
import { action, pot } from './goalpage.js';
import { box, calendar, categories, habitChart, projection, tryChart, words } from './habit_charts.js';
import { nudge, reminder } from './habit_nudge.js';
import { fill, t } from './i18n.js';

const heading = text => el('h3', {}, text);
const note = text => el('p', {}, text);
const tag = text => el('strong', { class: 'habit-tag' }, text);
const card = (...parts) => box('habit-card', ...parts);
const page = (...parts) => box('habit-paper', ...parts);
const cover = (title, detail, above) => el('header', { class: 'cover' }, above,
  el('h2', { tabindex: '-1', id: 'habit-heading' }, title), detail && note(detail));
const tap = (id, job, text, style = 'button primary wide') => action('habit-' + id, style, job, text);
const row = (id, job, ...parts) => action('habit-' + id, 'pot-row', job, ...parts, '›');
const monthly = n => words('monthly', { amount: rupees(n) });
const period = data => words('period', { n: data.expenses });
const allowed = (data, f) => !data.example && ['often', 'small', 'day'].includes(f.kind) &&
  !['running', 'unsure'].includes(data.try?.state);

function reason(goal) {
  if (!goal) return '';
  if (!goal.fixed && goal.sooner > 0) return goal.name + ' · ' +
    fill(goal.sooner === 1 ? 'goals_one_sooner' : 'goals_sooner', { count: goal.sooner });
  return goal.percent != null ? words('percent', goal) : goal.name;
}

function goalRow(data, jobs) {
  if (!data.goal) return data.example ? null : row('goal', jobs.goal, t('goals_question'));
  const balance = jobs.balance(data);
  const parts = [balance ? pot(balance) : null, el('bdi', {}, data.goal.name),
    balance ? el('strong', {}, rupees(balance.saved), ' ', fill('goals_of', { amount: rupees(balance.target) })) : null];
  return data.example ? box('pot-row', ...parts) : row('goal', jobs.goal, ...parts);
}

function first(data, jobs) {
  const need = ['days','expenses'].filter(k => data.missing[k] > 0)
    .map(k => note(words(k, { n: data.missing[k] })));
  return [cover(words('intro'), words('detail')), page(
    card(tag(words('quick')), heading(words('statement')), note(fill('statement_choose', { pdf: 'PDF', csv: 'CSV' })),
      tap('statement', jobs.statement, t('statement_open'))),
    box('habit-card habit-tell', heading(words('tell')), note('“' + t('first_example') + '”'), ...need),
    row('example', jobs.example, words('example')), goalRow(data, jobs))];
}

function findingCard(data, f, i, jobs, main = false) {
  const lead = main && f.saves > 0;
  return box('habit-card' + (f.kind === 'well' ? ' habit-well' : ''),
    lead ? tag(words('biggest')) : f.rising ? tag(words('up')) : null,
    heading(tap('finding-' + i, () => jobs.open(i), f.title + ' ›', 'pot-link')),
    habitChart(f), note(f.text), f.saves ? el('strong', {}, monthly(f.saves)) : null,
    lead && allowed(data, f) ? tap('try', () => jobs.open(i), words('try')) : null);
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
    el('span', {}, f.title), f.saves ? el('strong', {}, rupees(f.saves)) : null));
  if (data.could_free) summary.classList.toggle('habit-total', true);
  return [summary, page(
    lead ? findingCard(data, lead, 0, jobs, true) : note(words('none')),
    ...rows, others.length ? tap('all', jobs.all, fill('show_all', { count: data.findings.length }), 'pot-link') : null,
    goalRow(data, jobs), data.goal && !data.example ? tap('buy', jobs.buy, t('buy_open'), 'pot-link') : null),
    page(data.where.length ? card(heading(words('where')), categories(data.where)) : null,
      data.grid.length ? calendar(data) : null)];
}

function limit(usual, initial) {
  const input = el('input', { type: 'number', inputmode: 'numeric', id: 'habit-limit', min: 0, max: usual - 1, step: 1 });
  input.value = String(initial);
  return el('label', { class: 'habit-limit' }, words('limit'), input);
}

function detail(data, f, jobs) {
  const usual = Math.ceil(f.count / 4);
  return [cover(f.title, period(data), jobs.back()), page(projection(data, f),
    card(f.rising ? tag(words('up')) : null, heading(f.name || f.title), habitChart(f), note(f.text),
      f.saves ? el('strong', {}, monthly(f.saves)) : null),
    allowed(data, f) ? box('habit-start', f.kind === 'often' ? limit(usual, usual - 1) : null,
      tap('start', b => jobs.start(b, f, usual), words('try'))) : null)];
}

function running(data, trial, jobs) {
  const often = data.findings.find(f => f.id === trial.finding)?.kind === 'often';
  const remaining = trial.days.filter(d => d.state === 'ahead').length;
  return page(tryChart(trial),
    remaining ? note(fill(remaining === 1 ? 'goals_one_left' : 'goals_days', { count: remaining })) : null,
    note(words('track')), data.goal ? goalRow(data, jobs) : null,
    often ? card(limit(trial.usual, trial.limit), tap('change', jobs.change, t('save'), 'button wide')) : null,
    tap('stop', jobs.stop, words('stop'), 'pot-link'));
}

function result(data, trial, jobs) {
  const { goal, done } = data;
  const kept = trial.state === 'kept' && trial.saved > 0;
  const balance = jobs.balance(data);
  const previous = jobs.receipt?.id === trial.id ? jobs.receipt : null;
  const jar = !previous || previous.goal === goal?.id ? balance : null;
  return page(kept ? box('habit-reward', jar ? pot(jar, previous?.before) : null,
    heading(words('saved', { amount: rupees(trial.saved) }))) : tryChart(trial),
    kept && !previous && goal ? tap('put', jobs.put, words('put', { amount: rupees(trial.saved), name: goal.name })) : null,
    kept && !previous && !goal ? goalRow(data, jobs) : null,
    tap('later', jobs.overview, kept && !previous ? t('buy_later') : words('title'), 'button wide'),
    box('pot-ledger', words('worked'), el('strong', {}, done.kept + ' / ' + done.ended)),
    box('pot-ledger', words('total'), el('strong', {}, rupees(done.put))));
}

function trialScreen(data, jobs) {
  const trial = data.try;
  const head = cover(trial.title, trial.text, note(words('running') + ' · ' + dateName(trial.from) + ' – ' + dateName(trial.to)));
  if (trial.state === 'unsure') return [head, page(tryChart(trial), card(heading(words('ask')),
    tap('kept', jobs.kept, words('yes')), tap('missed', jobs.missed, words('no'), 'button wide')))];
  if (trial.state === 'running') return [head, running(data, trial, jobs),
    page(tap('overview', jobs.overview, words('title'), 'pot-link'))];
  return [head, result(data, trial, jobs)];
}

export function habitPage(data, screen, jobs) {
  const trial = !data.example && data.try && data.try.state !== 'stopped';
  if (screen === 'all') return findings(data, jobs);
  if (data.findings[screen]) return detail(data, data.findings[screen], jobs);
  const main = trial && screen !== 'overview' ? trialScreen(data, jobs) :
    data.ready ? overview(data, jobs) : first(data, jobs);
  if (!data.example) {
    const alert = data.nudges && data.nudge ? nudge(data.nudge, 'habit-mute') : null;
    if (alert) main.splice(1, 0, alert);
    if (trial && screen === 'overview') main.splice(1, 0, tap('back', jobs.home, data.try.title, 'pot-link habit-return'));
    if (data.try?.state === 'stopped') main.splice(1, 0, box('habit-return', data.try.text || data.try.title));
    if (!alert && (data.ready || trial || !data.nudges)) {
      main.at(-1).append(reminder(data.nudges, data.nudges ? 'habit-mute' : 'habit-remind'));
    }
  }
  return main;
}
