import { byId, el } from './dom.js';
import { dateName, dayName, rupees } from './format.js';
import { fill, t } from './i18n.js';
import { categoryNode, nameNode } from './labels.js';

let serial = 0;
export const days = (from, to) => (Date.parse(to) - Date.parse(from)) / 86400000;
export const line = (style, ...items) => el('div', { class: style }, ...items);
const strong = text => el('strong', {}, text);
const small = text => el('small', {}, text);
const name = goal => el('bdi', { class: 'pot-name' }, goal.name);
const of = goal => fill('goals_of', { amount: rupees(goal.target) });
const by = goal => goal.by ? fill('goals_by', { date: dateName(goal.by) }) : t('goals_undated');
export const target = goal => [rupees(goal.target), by(goal)].join(' ');

export function action(id, style, job, ...items) {
  const node = el('button', { id, type: 'button', class: style }, ...items);
  node.addEventListener('click', () => job(node));
  return node;
}

export function pot(goal, before = null) {
  const svg = byId('goal-pot').content.firstElementChild.cloneNode(true);
  const clip = 'jar-' + ++serial;
  svg.querySelector('clipPath').id = clip;
  svg.querySelector('.inside').setAttribute('clip-path', 'url(#' + clip + ')');
  const level = saved => (1 - Math.min(1, saved / goal.target)) * 66 + 'px';
  // Nothing in it yet: no coins either.
  if (!goal.saved) svg.querySelector('.inside').remove();
  svg.style.setProperty('--fill', level(goal.saved));
  if (before != null && before < goal.saved) {
    svg.style.setProperty('--before', level(before));
    svg.dataset.drop = 'yes';
  }
  return svg;
}

// Only separate complete sentences. A name or an amount can contain punctuation.
function story(text, last = false) {
  const cut = text.search(/[.!?।]\s+/u);
  if (cut < 0) return text;
  const a = text.slice(0, cut + 1), b = text.slice(cut + 1);
  return el('span', {}, last ? a : strong(a), last ? strong(b) : b);
}

/** What to do for it, in a few words. How much there is stands above already. */
function plan(goal) {
  if (goal.by && goal.rate_day && goal.state !== 'late') {
    // "About" is a round number: up to the next 50, so that it is never too little.
    const month = goal.rate_day * 30;
    return fill('goals_pace', { month: rupees(month < 1000 ? Math.ceil(month) : Math.ceil(month / 50) * 50),
      day: rupees(Math.ceil(goal.rate_day)) });
  }
  if (!goal.by) return goal.ready_on ? fill('goals_ready', { date: dateName(goal.ready_on) }) : t('goals_undated');
  return story(goal.text || by(goal));
}

function cover(goal, select) {
  if (!goal) return el('header', { class: 'cover' }, line('pot-pair welcome-pot', pot({ target: 1, saved: 0 }),
    el('h2', {}, t('goals_question'))));
  return el('header', { class: 'cover' },
    action('pot-' + goal.id, 'pot-pair lead-pot', () => select(goal), pot(goal),
      el('span', {}, name(goal), el('span', { class: 'pot-sum' }, rupees(goal.saved)), small([of(goal), goal.by && by(goal)].filter(Boolean).join(' · ')))),
    el('p', { class: 'pot-plan' }, plan(goal)));
}

function row(goal, select) {
  return action('pot-' + goal.id, 'pot-row', () => select(goal), pot(goal),
    el('span', {}, strong(name(goal)), small(goal.state === 'reached' ? t('goals_reached') : by(goal))),
    el('span', {}, strong(rupees(goal.saved)), small(of(goal))));
}

function starts(edit) {
  const examples = { trip: 'goals_trip', phone: 'goals_phone', festival: 'goals_festival', emergency: 'goals_emergency' };
  return line('pot-starts', ...Object.entries(examples).map(([key, word]) =>
    action('start-' + key, 'pot-row', () => edit({ name: t(word) }), pot({ target: 1, saved: 0 }), strong(t(word)))));
}

function spending(week, open) {
  const entries = week.entries.filter(e => e.date === week.today);
  const spent = entries.reduce((sum, e) => sum + Math.round(e.amount * 100), 0) / 100;
  return el('aside', { class: 'pot-spending' },
    action('goals-week', 'pot-link', open, t('goals_spent'), ' · ', rupees(spent)),
    ...entries.map(e => line('pot-ledger', line('', nameNode('strong', e.item), categoryNode('small', e.category)), strong(rupees(e.amount)))),
    el('h3', {}, t('this_week'), ' · ', rupees(week.total)),
    ...week.categories.map(c => line('pot-ledger', categoryNode('span', c.category), strong(rupees(c.amount)))));
}

export function overview(week, jobs) {
  const { goals, first, tip, reached, month } = week.goals;
  const lead = goals.find(g => g.id === first) ?? goals[0];
  const left = month?.goal?.today?.left;
  const page = line('pot-paper',
    left == null ? null : action('goals-limit', 'pot-ledger daily-limit', jobs.limit, t('goals_left'), strong(rupees(Math.max(0, left)))),
    ...goals.filter(g => g !== lead).map(g => row(g, jobs.select)),
    !lead ? starts(jobs.edit) : null,
    lead && tip?.text ? el('p', { class: 'pot-tip' }, story(tip.text, true)) : null,
    goals.length < 12 ? action('goals-new', 'pot-link new-pot', () => jobs.edit({}), '+ ', t('goals_new')) : null,
    line('pot-actions', lead || left != null ? action('goals-buy', 'button', jobs.buy, t('buy_open')) : null,
      left == null ? action('goals-limit', 'button', jobs.limit, t('goals_limit')) : null),
    reached.length ? el('h3', {}, t('goals_reached')) : null,
    ...reached.map(g => row(g, jobs.select)));
  return [line('pot-main', cover(lead, jobs.select), page), spending(week, jobs.week)];
}

function history(moves, today, undo) {
  const list = el('ul', { class: 'pot-moves' });
  for (const move of [...moves].sort((a, b) => b.day.localeCompare(a.day))) {
    const amount = (move.amount < 0 ? '− ' : '+ ') + rupees(Math.abs(move.amount));
    const date = dayName(move.day, today);
    const back = move.batch_id == null ? null : action('undo-' + move.id, 'pot-link',
      button => undo(move.batch_id, button), t('undo'));
    back?.setAttribute('aria-label', [t('undo'), amount, date].join(' '));
    list.append(el('li', { class: 'pot-ledger' }, strong(date), strong(amount), back));
  }
  return list;
}

export function progress(goal, today, before) {
  const left = goal.by && days(today, goal.by);
  const when = goal.state === 'reached' ? t('goals_reached') : left > 0
    ? fill(left === 1 ? 'goals_one_left' : 'goals_days', { count: left }) : goal.text || by(goal);
  return line('pot-pair pot-progress', pot(goal, before),
    line('', line('pot-sum', rupees(goal.saved)), goal.left > 0 ? small(fill('goals_to_go', { amount: rupees(goal.left) })) : null,
      strong(when), left > 0 && goal.state === 'late' ? small(goal.text) : null));
}

export function detail(goal, first, today, jobs) {
  const head = el('header', { class: 'cover' },
    action('goals-back', 'pot-link', jobs.open, '‹ ', t('goals_all')),
    el('h2', {}, name(goal)), el('p', {}, target(goal)));
  const put = action('goals-put', 'button primary', () => jobs.move(goal, 'put'), t('goals_put'));
  const take = action('goals-take', 'button', () => jobs.move(goal, 'take'), t('goals_take'));
  take.disabled = !goal.saved;
  const page = line('pot-paper', progress(goal, today),
    line('pot-actions', goal.state === 'reached' ? action('goals-new', 'button primary', () => jobs.edit({}), t('goals_new')) : put, take),
    goal.moves.length ? el('h3', {}, t('goals_moves')) : null, history(goal.moves, today, jobs.undo),
    el('p', { class: 'pot-note' }, t('goals_note')),
    line('pot-tools', action('goals-edit', 'pot-link', () => jobs.edit(goal), t('savings_change')),
      goal.id !== first && goal.state !== 'reached' ? action('goals-first', 'pot-link', b => jobs.first(goal, b), t('goals_first')) : null,
      action('goals-remove', 'pot-link', () => jobs.remove(goal), t('savings_remove'))));
  return line('pot-main', head, page);
}
